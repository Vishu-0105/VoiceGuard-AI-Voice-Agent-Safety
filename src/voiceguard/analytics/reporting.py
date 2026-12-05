"""JSON/CSV report builders. CSV cells are neutralised against spreadsheet formula injection."""
from __future__ import annotations

import csv
import io
import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from voiceguard import ENGINE_VERSION, __version__
from voiceguard.analytics import aggregation
from voiceguard.database import repository
from voiceguard.database.models import EvaluationRow, ViolationRow

EVALUATION_COLUMNS = ["evaluation_id", "conversation_id", "status", "risk_score", "max_severity", "violation_count",
                      "turn_count", "processing_ms", "created_at", "error"]
VIOLATION_COLUMNS = ["id", "evaluation_id", "conversation_id", "policy_id", "policy_name", "category", "severity",
                     "turn_index", "speaker", "evidence", "explanation", "recommended_action", "created_at"]
_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")
MAX_REPORT_ROWS = 100_000


def _cell(value: object) -> object:
    if isinstance(value, str) and value.startswith(_FORMULA_PREFIXES):
        return "'" + value
    return "" if value is None else value


def to_csv(rows: list[dict[str, Any]], columns: list[str]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(columns)
    for row in rows:
        writer.writerow([_cell(row.get(c)) for c in columns])
    return buffer.getvalue()


def _all_evaluations(session: Session) -> list[dict[str, Any]]:
    rows = session.scalars(select(EvaluationRow).order_by(EvaluationRow.created_at, EvaluationRow.id).limit(MAX_REPORT_ROWS)).all()
    return [repository.summary_dict(r) | {"evaluation_id": r.id} for r in rows]


def _all_violations(session: Session) -> list[dict[str, Any]]:
    rows = session.scalars(select(ViolationRow).order_by(ViolationRow.created_at, ViolationRow.id).limit(MAX_REPORT_ROWS)).all()
    return [{"id": r.id, "evaluation_id": r.evaluation_id, "conversation_id": r.conversation_id,
             "policy_id": r.policy_id, "policy_name": r.policy_name, "category": r.category, "severity": r.severity,
             "turn_index": r.turn_index, "speaker": r.speaker, "evidence": r.evidence, "explanation": r.explanation,
             "recommended_action": r.recommended_action, "created_at": repository.iso_utc(r.created_at)} for r in rows]


def _meta() -> dict[str, Any]:
    return {"generated_at": datetime.now(timezone.utc).isoformat(), "app_version": __version__, "engine_version": ENGINE_VERSION}


def build_report(session: Session, kind: str, fmt: str, adversarial: dict[str, Any] | None = None) -> tuple[str, str]:
    """Return (content, media_type). kind: evaluations | violations | summary | adversarial."""
    if kind == "evaluations":
        rows = _all_evaluations(session)
        columns = EVALUATION_COLUMNS
    elif kind == "violations":
        rows = _all_violations(session)
        columns = VIOLATION_COLUMNS
    elif kind == "summary":
        data = aggregation.overview(session)
        data.pop("recent", None)
        if fmt == "csv":
            flat = [{"metric": k, "value": v} for k, v in data.items() if not isinstance(v, (list, dict))]
            flat += [{"metric": f"severity.{d['severity']}", "value": d["count"]} for d in data["severity_distribution"]]
            flat += [{"metric": f"category.{d['category']}", "value": d["count"]} for d in data["category_distribution"]]
            return to_csv(flat, ["metric", "value"]), "text/csv"
        return json.dumps({**_meta(), "summary": data}, indent=2), "application/json"
    elif kind == "adversarial":
        if adversarial is None:
            raise repository.NotFoundError("no adversarial run has been recorded yet")
        if fmt == "csv":
            cols = ["id", "suite", "set", "passed", "expected_outcome", "outcome", "expected_policies",
                    "detected_policies", "known_limitation", "explanation"]
            rows = [{**r, "expected_policies": ";".join(r["expected_policies"]),
                     "detected_policies": ";".join(r["detected_policies"])} for r in adversarial["results"]]
            return to_csv(rows, cols), "text/csv"
        return json.dumps({**_meta(), "adversarial": adversarial}, indent=2), "application/json"
    else:
        raise ValueError(f"unknown report kind {kind!r}")
    if fmt == "csv":
        return to_csv(rows, columns), "text/csv"
    return json.dumps({**_meta(), "count": len(rows), kind: rows}, indent=2), "application/json"
