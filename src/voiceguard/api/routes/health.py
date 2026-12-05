from __future__ import annotations

import platform
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from voiceguard import ENGINE_VERSION, __version__
from voiceguard.api.dependencies import get_db, get_service, get_session, get_settings
from voiceguard.core.config import Settings
from voiceguard.database.database import Database
from voiceguard.database.models import EvaluationRow, PolicyRow
from voiceguard.invariants.invariant_checker import CATALOGUE
from voiceguard.services.evaluation_service import EvaluationService

router = APIRouter(prefix="/api", tags=["system"])


@router.get("/health")
def health(db: Database = Depends(get_db)) -> JSONResponse:
    """Liveness plus a real database round trip. Returns 503 when the database is unavailable."""
    database_ok = db.ping()
    body = {"status": "ok" if database_ok else "degraded", "database": "ok" if database_ok else "unavailable",
            "version": __version__, "engine_version": ENGINE_VERSION, "offline_mode": True,
            "api_key_required": False, "time": datetime.now(timezone.utc).isoformat()}
    return JSONResponse(body, status_code=200 if database_ok else 503)


@router.get("/system")
def system(session: Session = Depends(get_session), settings: Settings = Depends(get_settings),
           service: EvaluationService = Depends(get_service)) -> dict[str, Any]:
    active = sum(1 for p in session.scalars(select(PolicyRow)).all() if p.enabled)
    return {
        "version": __version__, "engine_version": ENGINE_VERSION, "python": platform.python_version(),
        "platform": platform.platform(),
        "database": {"status": "ok", "kind": "sqlite", "evaluations": session.scalar(select(func.count()).select_from(EvaluationRow)) or 0,
                     "policies": session.scalar(select(func.count()).select_from(PolicyRow)) or 0, "active_policies": active},
        "evaluation_engine": {"status": "ready", "type": "deterministic rule engine", "active_policies": active,
                              "invariants_enforced": len(CATALOGUE)},
        "integrations": {"llm_extension": "not installed (disabled)", "api_key_required": False,
                         "external_network_calls": "none", "offline_mode": True},
        "limits": {"max_upload_bytes": settings.max_upload_bytes, "max_turns": settings.max_turns,
                   "max_turn_chars": settings.max_turn_chars, "max_batch_size": settings.max_batch_size,
                   "max_benchmark_conversations": settings.max_benchmark_conversations,
                   "max_benchmark_concurrency": settings.max_benchmark_concurrency},
    }


@router.get("/invariants")
def invariants() -> list[dict[str, str]]:
    """The invariant catalogue: what is guaranteed, the limits of the guarantee, and the tests."""
    return [spec.__dict__ for spec in CATALOGUE]
