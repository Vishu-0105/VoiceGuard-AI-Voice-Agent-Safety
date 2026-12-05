"""Command line entry point: python -m voiceguard <command>."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from voiceguard.core.config import Settings


def prepare_app(app, load_samples: bool) -> int:  # type: ignore[no-untyped-def]
    """Initialise the database and (optionally) evaluate the bundled samples before serving.
    Returns the number of sample conversations evaluated."""
    from voiceguard.api.routes.samples import load_samples as run_samples
    from voiceguard.policies import policy_manager

    app.state.db.init_schema()
    with app.state.db.session() as session:
        policy_manager.seed_defaults(session)
    return run_samples(app.state.service, app.state.settings).summary.total if load_samples else 0


def _serve(args: argparse.Namespace) -> int:
    import uvicorn

    from voiceguard.api.app import create_app

    settings = Settings.from_env()
    app = create_app(settings)
    loaded = prepare_app(app, args.load_samples)
    if args.load_samples:
        print(f"Loaded {loaded} sample conversations.", flush=True)
    print(f"VoiceGuard running at http://{settings.host}:{settings.port}  (API docs: /docs)", flush=True)
    uvicorn.run(app, host=settings.host, port=settings.port, log_level="warning")
    return 0


def _init_db(_args: argparse.Namespace) -> int:
    from voiceguard.database.database import Database
    from voiceguard.policies import policy_manager

    settings = Settings.from_env()
    db = Database(settings.database_url)
    db.init_schema()
    with db.session() as session:
        seeded = policy_manager.seed_defaults(session)
    print(f"Database ready at {settings.database_url} ({seeded} default policies installed).")
    return 0


def _default_policies():  # type: ignore[no-untyped-def]
    from voiceguard.policies.default_policies import default_policies
    from voiceguard.policies.policy_models import Policy

    return [Policy(**p.model_dump(), builtin=True) for p in default_policies()]


def _adversarial(args: argparse.Namespace) -> int:
    from voiceguard.adversarial.adversarial_runner import AdversarialRunner
    from voiceguard.policies.policy_engine import PolicyCompiler

    settings = Settings.from_env()
    report = AdversarialRunner(settings).run(PolicyCompiler().compile_active(_default_policies()))
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2))
    cl = report["conversation_level"]
    print(f"Scenarios: {report['total']}  passed: {report['passed']}  unexpected failures: {report['unexpected_failures']}  "
          f"known-limitation failures: {report['known_limitation_failures']}")
    for suite in report["suites"]:
        print(f"  {suite['name']:<32}{suite['passed']}/{suite['total']}")
    print(f"Conversation-level: precision={cl['precision']} recall={cl['recall']} f1={cl['f1']} "
          f"FPR={cl['false_positive_rate']} FNR={cl['false_negative_rate']} {cl['confusion_matrix']}")
    print(f"Written to {out}")
    return 0 if report["unexpected_failures"] == 0 else 1


def _benchmark(args: argparse.Namespace) -> int:
    from voiceguard.benchmarks.benchmark_runner import run_suite

    reports = run_suite(Settings.from_env(), _default_policies(), args.suite)
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(reports, indent=2))
    print(f"{'workload':<26}{'mode':<10}{'conc':>5}{'n':>9}{'time_s':>9}{'conv/s':>9}{'mean':>8}{'p50':>8}{'p95':>8}{'p99':>8}{'err%':>7}")
    for r in reports:
        w, x, lat = r["workload"], r["results"], r["results"]["latency"]
        print(f"{r['name']:<26}{w['mode']:<10}{w['concurrency']:>5}{w['conversations']:>9}{x['total_time_s']:>9}"
              f"{x['throughput_per_s']:>9}{lat['mean_ms']:>8}{lat['p50_ms']:>8}{lat['p95_ms']:>8}{lat['p99_ms']:>8}{x['error_rate'] * 100:>7.2f}")
    print(f"Environment: {reports[0]['environment']}\nWritten to {out}")
    return 0


def _reports(args: argparse.Namespace) -> int:
    from voiceguard.analytics.reporting import build_report
    from voiceguard.database.database import Database

    settings = Settings.from_env()
    db = Database(settings.database_url)
    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    with db.session() as session:
        for kind in ("evaluations", "violations", "summary"):
            for fmt in ("json", "csv"):
                content, _ = build_report(session, kind, fmt)
                (out / f"voiceguard-{kind}.{fmt}").write_text(content)
    print(f"Reports written to {out}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="voiceguard")
    sub = parser.add_subparsers(dest="command", required=True)
    serve = sub.add_parser("serve", help="start the API and web UI")
    serve.add_argument("--load-samples", action="store_true", help="evaluate bundled sample conversations at start-up")
    serve.set_defaults(func=_serve)
    sub.add_parser("init-db", help="create the database and seed default policies").set_defaults(func=_init_db)
    adv = sub.add_parser("adversarial", help="run all labelled adversarial scenarios")
    adv.add_argument("--output", default="benchmarks/results/adversarial.json")
    adv.set_defaults(func=_adversarial)
    bench = sub.add_parser("benchmark", help="run the local benchmark suite")
    bench.add_argument("--suite", default="standard", choices=["standard", "stress"])
    bench.add_argument("--output", default="benchmarks/results/benchmark.json")
    bench.set_defaults(func=_benchmark)
    rep = sub.add_parser("reports", help="export JSON/CSV reports from the current database")
    rep.add_argument("--output-dir", default="reports")
    rep.set_defaults(func=_reports)
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
