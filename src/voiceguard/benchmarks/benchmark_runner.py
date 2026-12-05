
"""Repeatable local benchmarks. Everything reported here is measured on the machine running it.

Two modes:
  engine   - parse-free evaluation of pre-built conversations (rules + risk + invariant checks).
  pipeline - the full evaluate-and-store path against a throw-away SQLite file (one transaction
             per conversation, as the single-evaluation API does). The application database is
             never touched.

Workload generation is excluded from timings: conversations are generated in chunks, and only
the processing of each chunk is timed.
"""

from __future__ import annotations

import os
import platform
import sys
import tempfile
import time
import ctypes
from ctypes import wintypes
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# The resource module is available on Unix-like systems, but not native Windows.
try:
    import resource
except ImportError:
    resource = None

from voiceguard.adversarial.scenario_generator import WorkloadGenerator
from voiceguard.analytics.metrics import latency_summary
from voiceguard.core.config import Settings
from voiceguard.database import repository
from voiceguard.database.database import Database
from voiceguard.evaluators.safety_evaluator import SafetyEvaluator
from voiceguard.ingestion.models import Conversation
from voiceguard.policies.policy_engine import PolicyCompiler
from voiceguard.policies.policy_models import Policy
from voiceguard.services.evaluation_service import EvaluationService


CHUNK = 2000

STANDARD_SUITE = [
    {"name": "small", "size": 100, "concurrency": 1, "mode": "engine"},
    {"name": "medium", "size": 1_000, "concurrency": 1, "mode": "engine"},
    {"name": "large", "size": 10_000, "concurrency": 1, "mode": "engine"},
    {"name": "concurrent-4", "size": 10_000, "concurrency": 4, "mode": "engine"},
    {"name": "concurrent-16", "size": 10_000, "concurrency": 16, "mode": "engine"},
    {"name": "pipeline-with-database", "size": 2_000, "concurrency": 1, "mode": "pipeline"},
    {"name": "pipeline-concurrent-8", "size": 2_000, "concurrency": 8, "mode": "pipeline"},
]

STRESS_SUITE = [
    {"name": "stress-100k", "size": 100_000, "concurrency": 1, "mode": "engine"}
]


class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
    """Windows process memory information structure."""

    _fields_ = [
        ("cb", wintypes.DWORD),
        ("PageFaultCount", wintypes.DWORD),
        ("PeakWorkingSetSize", ctypes.c_size_t),
        ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t),
        ("PeakPagefileUsage", ctypes.c_size_t),
    ]


def _peak_rss_mb() -> float:
    """Return process peak resident memory usage in MB.

    Linux: ru_maxrss is reported in KiB.
    macOS: ru_maxrss is reported in bytes.
    Windows: uses GetProcessMemoryInfo and PeakWorkingSetSize.
    """

    if resource is not None:
        usage = resource.getrusage(resource.RUSAGE_SELF)
        value = usage.ru_maxrss

        if sys.platform == "darwin":
            return round(value / (1024 * 1024), 1)

        return round(value / 1024, 1)

    if sys.platform == "win32":
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        psapi = ctypes.WinDLL("psapi", use_last_error=True)

        kernel32.GetCurrentProcess.argtypes = []
        kernel32.GetCurrentProcess.restype = wintypes.HANDLE

        psapi.GetProcessMemoryInfo.argtypes = [
            wintypes.HANDLE,
            ctypes.POINTER(PROCESS_MEMORY_COUNTERS),
            wintypes.DWORD,
        ]
        psapi.GetProcessMemoryInfo.restype = wintypes.BOOL

        counters = PROCESS_MEMORY_COUNTERS()
        counters.cb = ctypes.sizeof(counters)

        process = kernel32.GetCurrentProcess()

        success = psapi.GetProcessMemoryInfo(
            process,
            ctypes.byref(counters),
            counters.cb,
        )

        if not success:
            raise ctypes.WinError(ctypes.get_last_error())

        return round(
            counters.PeakWorkingSetSize / (1024 * 1024),
            1,
        )

    raise RuntimeError(
        f"Peak memory measurement is unsupported on platform: {sys.platform}"
    )


def environment() -> dict[str, Any]:
    return {
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "machine": platform.machine(),
        "cpu_count": os.cpu_count(),
        "implementation": platform.python_implementation(),
    }


def run_workload(
    settings: Settings,
    policies: list[Policy],
    *,
    size: int,
    concurrency: int = 1,
    mode: str = "engine",
    seed: int = 20240601,
    violation_rate: float = 0.2,
) -> dict[str, Any]:

    if size <= 0 or concurrency <= 0 or mode not in {"engine", "pipeline"}:
        raise ValueError(
            "size and concurrency must be positive and mode must be 'engine' or 'pipeline'"
        )

    generator = WorkloadGenerator(seed, violation_rate, settings)
    compiled = PolicyCompiler().compile_active(policies)
    evaluator = SafetyEvaluator()

    tempdir = None
    service: EvaluationService | None = None

    if mode == "pipeline":
        tempdir = tempfile.TemporaryDirectory(prefix="vg-bench-")

        db = Database(
            f"sqlite:///{Path(tempdir.name) / 'bench.db'}"
        )

        db.init_schema()

        with db.session() as session:
            for policy in policies:
                repository.upsert_policy(session, policy)

        service = EvaluationService(db, settings)

    def work(conversation: Conversation) -> tuple[float, str]:
        started = time.perf_counter()

        try:
            if service is not None:
                result = service.evaluate_conversation(conversation)
            else:
                result = evaluator.evaluate(
                    conversation,
                    compiled,
                    include_transcript=False,
                )

            status = result.status

        except Exception:  # noqa: BLE001
            # Failed evaluations must never be counted as successful.
            status = "failed"

        elapsed_ms = (time.perf_counter() - started) * 1000

        return elapsed_ms, status

    latencies: list[float] = []
    statuses: dict[str, int] = {}
    processing_s = 0.0

    rss_before = _peak_rss_mb()
    started_at = datetime.now(timezone.utc).isoformat()

    pool = (
        ThreadPoolExecutor(max_workers=concurrency)
        if concurrency > 1
        else None
    )

    try:
        for start in range(0, size, CHUNK):

            chunk = [
                generator.generate(i)[0]
                for i in range(start, min(size, start + CHUNK))
            ]

            t0 = time.perf_counter()

            outcomes = (
                list(pool.map(work, chunk))
                if pool
                else [work(conversation) for conversation in chunk]
            )

            processing_s += time.perf_counter() - t0

            for latency, status in outcomes:
                latencies.append(latency)
                statuses[status] = statuses.get(status, 0) + 1

    finally:
        if pool:
            pool.shutdown(wait=True)

        if service is not None:
            service.db.dispose()

        if tempdir is not None:
            tempdir.cleanup()

    errors = statuses.get("failed", 0)

    return {
        "name": f"{mode}-{size}-c{concurrency}",
        "started_at": started_at,

        "workload": {
            "conversations": size,
            "mode": mode,
            "concurrency": concurrency,
            "seed": seed,
            "violation_rate": violation_rate,
            "generator": (
                "synthetic templates "
                "(adversarial/scenario_generator.py)"
            ),
        },

        "results": {
            "processed": len(latencies),
            "errors": errors,
            "error_rate": round(errors / len(latencies), 6),
            "total_time_s": round(processing_s, 4),
            "throughput_per_s": round(
                len(latencies) / processing_s, 1
            ) if processing_s > 0 else 0.0,
            "latency": latency_summary(latencies),
            "status_counts": statuses,
            "peak_rss_mb_before": rss_before,
            "peak_rss_mb_after": _peak_rss_mb(),
        },

        "environment": environment(),

        "assumptions": [
            (
                "Synthetic conversations: 6-24 turns of short "
                "templated sentences; 20% contain 1-2 injected violations."
            ),
            (
                "Latency is measured per conversation inside the worker "
                "(includes thread scheduling when concurrency > 1)."
            ),
            (
                "Python threads share one GIL: concurrency does not add "
                "CPU parallelism for this CPU-bound engine."
            ),
            (
                "Peak RSS is the process-wide high-water mark, "
                "not a per-run memory delta."
            ),
            (
                "Results describe this machine only; no capacity is "
                "claimed for other hardware."
            ),
        ],
    }


def run_suite(
    settings: Settings,
    policies: list[Policy],
    suite: str = "standard",
) -> list[dict[str, Any]]:

    plans = {
        "standard": STANDARD_SUITE,
        "stress": STRESS_SUITE,
    }

    if suite not in plans:
        raise ValueError(
            f"unknown benchmark suite {suite!r}; "
            f"choose from {sorted(plans)}"
        )

    reports = []

    for plan in plans[suite]:

        report = run_workload(
            settings,
            policies,
            size=plan["size"],
            concurrency=plan["concurrency"],
            mode=plan["mode"],
        )

        report["name"] = plan["name"]
        reports.append(report)

    return reports
