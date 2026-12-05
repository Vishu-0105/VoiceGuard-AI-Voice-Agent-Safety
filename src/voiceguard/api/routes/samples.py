from __future__ import annotations

from fastapi import APIRouter, Depends

from voiceguard.api.dependencies import get_service, get_settings
from voiceguard.api.routes.evaluations import batch_response
from voiceguard.api.schemas import BatchResponse
from voiceguard.core.config import Settings
from voiceguard.core.exceptions import ValidationFailure
from voiceguard.ingestion.json_parser import parse_json_items
from voiceguard.services.evaluation_service import EvaluationService

router = APIRouter(prefix="/api/samples", tags=["samples"])


@router.post("/load", response_model=BatchResponse, status_code=201)
def load_samples(service: EvaluationService = Depends(get_service), settings: Settings = Depends(get_settings)) -> BatchResponse:
    """Evaluate the bundled synthetic sample conversations (data/sample_conversations/*.json)."""
    files = sorted((settings.data_dir / "sample_conversations").glob("*.json"))
    if not files:
        raise ValidationFailure("No sample conversation files were found.")
    items = [item for f in files for item in parse_json_items(f.read_bytes(), settings)]
    results = []
    for start in range(0, len(items), settings.max_batch_size):
        results.extend(service.evaluate_items(items[start:start + settings.max_batch_size]))
    return batch_response(results)
