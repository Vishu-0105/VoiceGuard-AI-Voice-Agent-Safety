from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends

from voiceguard.adversarial.adversarial_runner import AdversarialRunner
from voiceguard.api.dependencies import get_db, get_runner, get_service
from voiceguard.api.schemas import AdversarialRunRequest
from voiceguard.core.exceptions import NotFoundError, ValidationFailure
from voiceguard.database import repository
from voiceguard.database.database import Database
from voiceguard.services.evaluation_service import EvaluationService

router = APIRouter(prefix="/api/adversarial", tags=["adversarial"])


@router.get("/suites")
def suites(runner: AdversarialRunner = Depends(get_runner)) -> list[dict[str, Any]]:
    return runner.suites()


@router.post("/run")
def run(body: AdversarialRunRequest, runner: AdversarialRunner = Depends(get_runner),
        service: EvaluationService = Depends(get_service), db: Database = Depends(get_db)) -> dict[str, Any]:
    """Run suites against the CURRENT active policies (results are recorded, evaluations are not stored)."""
    known = {s["name"] for s in runner.suites()}
    unknown = sorted(set(body.suites or []) - known)
    if unknown:
        raise ValidationFailure(f"unknown suite(s): {', '.join(unknown)}")
    report = runner.run(service.active_policies(), body.suites)
    with db.session() as session:
        repository.save_run(session, "adversarial", report)
    return report


@router.get("/runs/latest")
def latest(db: Database = Depends(get_db)) -> dict[str, Any]:
    with db.session() as session:
        runs = repository.list_runs(session, "adversarial", 1)
    if not runs:
        raise NotFoundError("no adversarial run recorded yet")
    return runs[0]
