from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends
from fastapi.responses import Response
from sqlalchemy.orm import Session

from voiceguard.analytics.reporting import build_report
from voiceguard.api.dependencies import get_session
from voiceguard.database import repository

router = APIRouter(prefix="/api/reports", tags=["reports"])


@router.get("/{kind}")
def download(kind: Literal["evaluations", "violations", "summary", "adversarial"], format: Literal["json", "csv"] = "json",
             session: Session = Depends(get_session)) -> Response:
    adversarial = None
    if kind == "adversarial":
        runs = repository.list_runs(session, "adversarial", 1)
        adversarial = runs[0] if runs else None
    content, media_type = build_report(session, kind, format, adversarial)
    return Response(content, media_type=media_type,
                    headers={"Content-Disposition": f'attachment; filename="voiceguard-{kind}.{format}"'})
