from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy.orm import Session

from voiceguard.api.dependencies import get_service, get_session, get_settings
from voiceguard.api.schemas import BatchRequest, BatchResponse, BatchSummary, EvaluateRequest
from voiceguard.core.config import Settings
from voiceguard.core.exceptions import ValidationFailure
from voiceguard.database import repository
from voiceguard.evaluators.models import EvaluationResult
from voiceguard.ingestion.csv_parser import parse_csv_items
from voiceguard.ingestion.json_parser import conversation_from_object, parse_json_items
from voiceguard.ingestion.models import ParsedItem
from voiceguard.ingestion.transcript_parser import parse_transcript
from voiceguard.ingestion.validation import build_conversation
from voiceguard.services.evaluation_service import EvaluationService

router = APIRouter(prefix="/api/evaluations", tags=["evaluations"])


def batch_response(results: list[EvaluationResult]) -> BatchResponse:
    counts = {s: sum(r.status == s for r in results) for s in ("safe", "flagged", "critical", "failed")}
    return BatchResponse(summary=BatchSummary(total=len(results), **counts), results=results)


@router.post("", response_model=EvaluationResult, status_code=201)
def evaluate_one(body: EvaluateRequest, service: EvaluationService = Depends(get_service),
                 settings: Settings = Depends(get_settings)) -> EvaluationResult:
    """Evaluate a single conversation. Malformed input is rejected with 422 (nothing is stored)."""
    if body.transcript is not None:
        conversation = parse_transcript(body.transcript, body.conversation_id, settings)
    else:
        conversation = conversation_from_object({"conversation_id": body.conversation_id, "turns": body.turns}, settings)
    return service.evaluate_conversation(conversation)


@router.post("/batch", response_model=BatchResponse, status_code=201)
def evaluate_batch(body: BatchRequest, service: EvaluationService = Depends(get_service),
                   settings: Settings = Depends(get_settings)) -> BatchResponse:
    """Evaluate up to 500 conversations. Invalid items are stored as 'failed', never as safe."""
    items: list[ParsedItem] = []
    for index, entry in enumerate(body.conversations):
        raw_id = entry.get("conversation_id")
        label = raw_id if isinstance(raw_id, str) and raw_id.strip() else f"item_{index}"
        try:
            items.append(ParsedItem(index, label, conversation=conversation_from_object(entry, settings)))
        except ValidationFailure as exc:
            items.append(ParsedItem(index, label[:128], error=str(exc)))
    return batch_response(service.evaluate_items(items))


@router.post("/upload", response_model=BatchResponse, status_code=201)
def upload(file: UploadFile = File(...), service: EvaluationService = Depends(get_service),
           settings: Settings = Depends(get_settings)) -> BatchResponse:
    """Upload a .json or .csv file of conversations (size-limited, validated)."""
    name = (file.filename or "").lower()
    data = file.file.read(settings.max_upload_bytes + 1)
    if len(data) > settings.max_upload_bytes:
        raise HTTPException(413, f"File exceeds {settings.max_upload_bytes} bytes.")
    if name.endswith(".json"):
        items = parse_json_items(data, settings)
    elif name.endswith(".csv"):
        items = parse_csv_items(data, settings)
    else:
        raise ValidationFailure("Only .json and .csv files are supported.")
    return batch_response(service.evaluate_items(items))


@router.get("")
def list_evaluations(q: str | None = Query(None, max_length=128), status: Literal["safe", "flagged", "critical", "failed"] | None = None,
                     severity: Literal["low", "medium", "high", "critical"] | None = None,
                     page: int = Query(1, ge=1), page_size: int = Query(25, ge=1, le=200),
                     sort: Literal["created_at", "risk_score", "violation_count", "processing_ms"] = "created_at",
                     order: Literal["asc", "desc"] = "desc", session: Session = Depends(get_session)) -> dict[str, Any]:
    items, total = repository.list_evaluations(session, q=q, status=status, severity=severity, page=page,
                                               page_size=page_size, sort=sort, descending=order == "desc")
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.get("/{evaluation_id}", response_model=EvaluationResult)
def get_evaluation(evaluation_id: str, session: Session = Depends(get_session)) -> EvaluationResult:
    return repository.get_evaluation(session, evaluation_id)


@router.delete("")
def clear(session: Session = Depends(get_session)) -> dict[str, int]:
    """Delete all stored evaluations and violations (policies and settings are kept)."""
    return {"deleted": repository.clear_evaluations(session)}
