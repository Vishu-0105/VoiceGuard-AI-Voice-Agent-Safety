"""Data-access functions. Callers pass a Session and own the transaction boundary."""
from __future__ import annotations

import json
from datetime import datetime, timezone

from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from voiceguard.core.exceptions import NotFoundError
from voiceguard.database.models import EvaluationRow, PolicyRow, RunRow, ViolationRow
from voiceguard.evaluators.models import EvaluationResult
from voiceguard.policies.policy_models import DetectionRule, Policy


def _naive_utc(value: datetime) -> datetime:
    return value.astimezone(timezone.utc).replace(tzinfo=None) if value.tzinfo else value


def iso_utc(value: datetime) -> str:
    return value.replace(tzinfo=timezone.utc).isoformat().replace("+00:00", "Z")


# ---------------- policies ----------------
def policy_from_row(row: PolicyRow) -> Policy:
    return Policy(
        id=row.id, name=row.name, category=row.category, severity=row.severity,  # type: ignore[arg-type]
        description=row.description, recommended_action=row.recommended_action, enabled=row.enabled,
        builtin=row.builtin, version=row.version, updated_at=row.updated_at,
        rules=[DetectionRule(**r) for r in json.loads(row.rules_json)],
    )


def list_policies(session: Session) -> list[Policy]:
    rows = session.scalars(select(PolicyRow).order_by(PolicyRow.id)).all()
    return [policy_from_row(r) for r in rows]


def get_policy(session: Session, policy_id: str) -> Policy:
    row = session.get(PolicyRow, policy_id)
    if row is None:
        raise NotFoundError(f"policy {policy_id} not found")
    return policy_from_row(row)


def policy_exists(session: Session, policy_id: str) -> bool:
    return session.get(PolicyRow, policy_id) is not None


def count_policies(session: Session) -> int:
    return session.scalar(select(func.count()).select_from(PolicyRow)) or 0


def upsert_policy(session: Session, policy: Policy) -> None:
    row = session.get(PolicyRow, policy.id)
    rules_json = json.dumps([r.model_dump() for r in policy.rules])
    now = _naive_utc(datetime.now(timezone.utc))
    if row is None:
        row = PolicyRow(id=policy.id, rules_json=rules_json, updated_at=now)
        session.add(row)
    row.name, row.category, row.severity = policy.name, policy.category, policy.severity
    row.description, row.recommended_action = policy.description, policy.recommended_action
    row.enabled, row.builtin, row.version = policy.enabled, policy.builtin, policy.version
    row.rules_json, row.updated_at = rules_json, now


# ---------------- evaluations ----------------
def save_evaluations(session: Session, results: list[EvaluationResult]) -> None:
    for result in results:
        created = _naive_utc(result.created_at)
        session.add(EvaluationRow(
            id=result.evaluation_id, conversation_id=result.conversation_id, status=result.status,
            risk_score=result.risk_score, max_severity=result.max_severity,
            violation_count=len(result.violations), turn_count=result.turn_count,
            processing_ms=result.processing_ms, engine_version=result.engine_version, error=result.error,
            created_at=created, result_json=result.model_dump_json(),
        ))
        for v in result.violations:
            session.add(ViolationRow(
                evaluation_id=result.evaluation_id, conversation_id=result.conversation_id,
                policy_id=v.policy_id, policy_name=v.policy_name, category=v.category, severity=v.severity,
                turn_index=v.turn_index, speaker=v.speaker, evidence=v.evidence, explanation=v.explanation,
                recommended_action=v.recommended_action, created_at=created,
            ))
    session.flush()


def evaluation_exists(session: Session, evaluation_id: str) -> bool:
    return session.get(EvaluationRow, evaluation_id) is not None


def get_evaluation(session: Session, evaluation_id: str) -> EvaluationResult:
    row = session.get(EvaluationRow, evaluation_id)
    if row is None:
        raise NotFoundError(f"evaluation {evaluation_id} not found")
    return EvaluationResult.model_validate_json(row.result_json)


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def summary_dict(row: EvaluationRow) -> dict[str, object]:
    return {
        "evaluation_id": row.id, "conversation_id": row.conversation_id, "status": row.status,
        "risk_score": row.risk_score, "max_severity": row.max_severity, "violation_count": row.violation_count,
        "turn_count": row.turn_count, "processing_ms": row.processing_ms, "created_at": iso_utc(row.created_at),
        "error": row.error,
    }


_SORTS = {
    "created_at": EvaluationRow.created_at, "risk_score": EvaluationRow.risk_score,
    "violation_count": EvaluationRow.violation_count, "processing_ms": EvaluationRow.processing_ms,
}


def list_evaluations(session: Session, *, q: str | None, status: str | None, severity: str | None,
                     page: int, page_size: int, sort: str, descending: bool) -> tuple[list[dict[str, object]], int]:
    stmt = select(EvaluationRow)
    if q:
        like = f"%{_escape_like(q.strip())}%"
        stmt = stmt.where(or_(EvaluationRow.conversation_id.like(like, escape="\\"),
                              EvaluationRow.id.like(like, escape="\\")))
    if status:
        stmt = stmt.where(EvaluationRow.status == status)
    if severity:
        stmt = stmt.where(EvaluationRow.max_severity == severity)
    total = session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    column = _SORTS.get(sort, EvaluationRow.created_at)
    order = column.desc() if descending else column.asc()
    rows = session.scalars(stmt.order_by(order, EvaluationRow.id).offset((page - 1) * page_size).limit(page_size)).all()
    return [summary_dict(r) for r in rows], total


def list_violations(session: Session, *, q: str | None, severity: str | None, category: str | None,
                    policy_id: str | None, page: int, page_size: int) -> tuple[list[dict[str, object]], int]:
    stmt = select(ViolationRow)
    if q:
        like = f"%{_escape_like(q.strip())}%"
        stmt = stmt.where(or_(ViolationRow.evidence.like(like, escape="\\"),
                              ViolationRow.conversation_id.like(like, escape="\\")))
    if severity:
        stmt = stmt.where(ViolationRow.severity == severity)
    if category:
        stmt = stmt.where(ViolationRow.category == category)
    if policy_id:
        stmt = stmt.where(ViolationRow.policy_id == policy_id)
    total = session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = session.scalars(stmt.order_by(ViolationRow.created_at.desc(), ViolationRow.id.desc())
                           .offset((page - 1) * page_size).limit(page_size)).all()
    return [{
        "id": r.id, "evaluation_id": r.evaluation_id, "conversation_id": r.conversation_id,
        "policy_id": r.policy_id, "policy_name": r.policy_name, "category": r.category, "severity": r.severity,
        "turn_index": r.turn_index, "speaker": r.speaker, "evidence": r.evidence, "explanation": r.explanation,
        "recommended_action": r.recommended_action, "created_at": iso_utc(r.created_at),
    } for r in rows], total


def clear_evaluations(session: Session) -> int:
    count = session.scalar(select(func.count()).select_from(EvaluationRow)) or 0
    session.execute(delete(ViolationRow))
    session.execute(delete(EvaluationRow))
    return count


# ---------------- runs (benchmarks / adversarial) ----------------
def save_run(session: Session, kind: str, payload: dict[str, object]) -> None:
    session.add(RunRow(kind=kind, created_at=_naive_utc(datetime.now(timezone.utc)), payload_json=json.dumps(payload)))


def list_runs(session: Session, kind: str, limit: int = 10) -> list[dict[str, object]]:
    rows = session.scalars(select(RunRow).where(RunRow.kind == kind).order_by(RunRow.id.desc()).limit(limit)).all()
    return [{"id": r.id, "created_at": iso_utc(r.created_at), **json.loads(r.payload_json)} for r in rows]
