"""Helpers that turn invariant checks into hard failures and support determinism/identity checks."""
from __future__ import annotations

import hashlib
import json
from collections.abc import Collection, Sequence

from voiceguard.core.exceptions import InvariantViolation
from voiceguard.evaluators.models import EvaluationResult
from voiceguard.invariants.invariant_checker import check_result


def verify_result(result: EvaluationResult, active_policy_ids: Collection[str]) -> None:
    """Raise InvariantViolation if any runtime invariant is broken."""
    problems = check_result(result, active_policy_ids)
    if problems:
        invariant_id = problems[0].split(":", 1)[0]
        raise InvariantViolation(invariant_id, "; ".join(problems))


def result_fingerprint(result: EvaluationResult) -> str:
    """Hash of everything deterministic about a result (excludes ids, time and duration)."""
    payload = result.model_dump(mode="json", exclude={"evaluation_id", "created_at", "processing_ms"})
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def verify_batch_identity(conversation_ids: Sequence[str], results: Sequence[EvaluationResult]) -> None:
    """Raise InvariantViolation unless results line up one-to-one, in order, with the inputs."""
    if len(conversation_ids) != len(results) or any(c != r.conversation_id for c, r in zip(conversation_ids, results)):
        raise InvariantViolation("I9", "batch results do not match input conversation ids/order")
