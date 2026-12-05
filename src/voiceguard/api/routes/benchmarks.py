from __future__ import annotations

import threading
from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from voiceguard.api.dependencies import get_db, get_settings
from voiceguard.api.schemas import BenchmarkRequest
from voiceguard.benchmarks.benchmark_runner import run_workload
from voiceguard.core.config import Settings
from voiceguard.core.exceptions import ValidationFailure
from voiceguard.database import repository
from voiceguard.database.database import Database

router = APIRouter(prefix="/api/benchmarks", tags=["benchmarks"])
_busy = threading.Lock()  # one benchmark at a time: concurrent runs would corrupt each other's timings


@router.post("/run")
def run(body: BenchmarkRequest, db: Database = Depends(get_db), settings: Settings = Depends(get_settings)) -> dict[str, Any]:
    if body.size > settings.max_benchmark_conversations:
        raise ValidationFailure(f"size is limited to {settings.max_benchmark_conversations} conversations per UI/API run; "
                                "use `make benchmark` for larger runs.")
    if body.concurrency > settings.max_benchmark_concurrency:
        raise ValidationFailure(f"concurrency is limited to {settings.max_benchmark_concurrency}.")
    if not _busy.acquire(blocking=False):
        raise HTTPException(409, "A benchmark is already running.")
    try:
        with db.session() as session:
            policies = repository.list_policies(session)
        report = run_workload(settings, policies, size=body.size, concurrency=body.concurrency, mode=body.mode)
        with db.session() as session:
            repository.save_run(session, "benchmark", report)
        return report
    finally:
        _busy.release()


@router.get("/runs")
def runs(db: Database = Depends(get_db)) -> list[dict[str, Any]]:
    with db.session() as session:
        return repository.list_runs(session, "benchmark", 20)
