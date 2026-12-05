"""Database aggregations behind the overview dashboard. Every number comes from stored rows."""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from voiceguard.database import repository
from voiceguard.database.models import EvaluationRow, ViolationRow
from voiceguard.policies.policy_models import SEVERITY_RANK

_BUCKETS = ((timedelta(hours=2), "%Y-%m-%d %H:%M"), (timedelta(hours=48), "%Y-%m-%d %H:00"), (timedelta.max, "%Y-%m-%d"))


def _trend(session: Session) -> list[dict[str, Any]]:
    bounds = session.execute(select(func.min(EvaluationRow.created_at), func.max(EvaluationRow.created_at))).one()
    if bounds[0] is None:
        return []
    first, last = (datetime.fromisoformat(str(b)) if isinstance(b, str) else b for b in bounds)
    fmt = next(f for limit, f in _BUCKETS if (last - first) <= limit)
    bucket = func.strftime(fmt, EvaluationRow.created_at)
    rows = session.execute(
        select(bucket, func.count(),
               func.sum(case((EvaluationRow.status == "safe", 1), else_=0)),
               func.sum(case((EvaluationRow.status == "flagged", 1), else_=0)),
               func.sum(case((EvaluationRow.status == "critical", 1), else_=0)),
               func.sum(case((EvaluationRow.status == "failed", 1), else_=0)))
        .group_by(bucket).order_by(bucket)).all()
    return [{"bucket": r[0], "total": r[1], "safe": int(r[2]), "flagged": int(r[3]), "critical": int(r[4]),
             "failed": int(r[5])} for r in rows]


def overview(session: Session) -> dict[str, Any]:
    status_counts = dict(session.execute(select(EvaluationRow.status, func.count()).group_by(EvaluationRow.status)).all())
    total = sum(status_counts.values())
    safe, flagged = status_counts.get("safe", 0), status_counts.get("flagged", 0)
    critical, failed = status_counts.get("critical", 0), status_counts.get("failed", 0)
    assessed = safe + flagged + critical
    severity = dict(session.execute(select(ViolationRow.severity, func.count()).group_by(ViolationRow.severity)).all())
    categories = session.execute(select(ViolationRow.category, func.count()).group_by(ViolationRow.category)
                                 .order_by(func.count().desc())).all()
    policies = session.execute(select(ViolationRow.policy_id, ViolationRow.policy_name, func.count())
                               .group_by(ViolationRow.policy_id, ViolationRow.policy_name)
                               .order_by(func.count().desc()).limit(8)).all()
    avg_risk, avg_ms = session.execute(select(func.avg(EvaluationRow.risk_score), func.avg(EvaluationRow.processing_ms))).one()
    recent, _ = repository.list_evaluations(session, q=None, status=None, severity=None, page=1, page_size=8,
                                            sort="created_at", descending=True)
    return {
        "total_conversations": total, "assessed": assessed, "safe": safe, "flagged": flagged, "critical": critical,
        "failed": failed,
        "detection_rate": round((flagged + critical) / assessed, 4) if assessed else None,
        "violation_total": sum(severity.values()),
        "avg_risk_score": round(float(avg_risk), 1) if avg_risk is not None else None,
        "avg_processing_ms": round(float(avg_ms), 3) if avg_ms is not None else None,
        "severity_distribution": [{"severity": s, "count": severity.get(s, 0)} for s in sorted(SEVERITY_RANK, key=SEVERITY_RANK.__getitem__, reverse=True)],
        "category_distribution": [{"category": c, "count": n} for c, n in categories],
        "top_policies": [{"policy_id": i, "policy_name": n, "count": c} for i, n, c in policies],
        "trend": _trend(session),
        "recent": recent,
    }
