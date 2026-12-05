from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from voiceguard.analytics import aggregation
from voiceguard.api.dependencies import get_session
from voiceguard.database import repository

router = APIRouter(prefix="/api", tags=["analytics"])


@router.get("/analytics/overview")
def overview(session: Session = Depends(get_session)) -> dict[str, Any]:
    return aggregation.overview(session)


@router.get("/violations")
def violations(q: str | None = Query(None, max_length=128), severity: str | None = Query(None, pattern="^(low|medium|high|critical)$"),
               category: str | None = Query(None, max_length=80), policy_id: str | None = Query(None, max_length=32),
               page: int = Query(1, ge=1), page_size: int = Query(25, ge=1, le=200),
               session: Session = Depends(get_session)) -> dict[str, Any]:
    items, total = repository.list_violations(session, q=q, severity=severity, category=category,
                                              policy_id=policy_id, page=page, page_size=page_size)
    return {"items": items, "total": total, "page": page, "page_size": page_size}
