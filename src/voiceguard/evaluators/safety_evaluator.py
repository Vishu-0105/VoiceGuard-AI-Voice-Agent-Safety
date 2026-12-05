"""Orchestrates one evaluation: rules -> risk -> status -> invariant verification.

Any failure (including an invariant violation) becomes status 'failed', never 'safe' (I2).
"""
from __future__ import annotations

import logging
import time
import uuid
from datetime import datetime, timezone

from voiceguard import ENGINE_VERSION
from voiceguard.core.exceptions import InvariantViolation
from voiceguard.core.logging import log_event
from voiceguard.evaluators.models import EvaluationResult, PolicyRef, TranscriptTurn
from voiceguard.evaluators.risk_assessment import max_severity, risk_score, status_for
from voiceguard.evaluators.rule_evaluator import evaluate_rules
from voiceguard.ingestion.models import Conversation
from voiceguard.invariants.verification import verify_result
from voiceguard.policies.policy_engine import CompiledPolicy

logger = logging.getLogger(__name__)


def new_evaluation_id() -> str:
    return f"ev_{uuid.uuid4().hex[:16]}"


def _summary(status: str, violations: list) -> str:
    if status == "safe":
        return "No active policy was violated."
    names = sorted({v.policy_name for v in violations})
    return f"{len(violations)} violation(s) across {len(names)} polic{'y' if len(names) == 1 else 'ies'}: " + "; ".join(names) + "."


class SafetyEvaluator:
    """Stateless: safe to share across threads."""

    def evaluate(self, conversation: Conversation, policies: list[CompiledPolicy], *,
                 include_transcript: bool = True) -> EvaluationResult:
        started = time.perf_counter()
        refs = [PolicyRef(id=p.policy_id, version=p.version) for p in policies]
        transcript = [TranscriptTurn(index=t.index, speaker=t.speaker, role=t.role, text=t.text)
                      for t in conversation.turns] if include_transcript else []
        if not policies:
            # With nothing to check, "safe" would be a false assurance (I2): report failure instead.
            return self.failed(conversation.conversation_id,
                               "No active policies are enabled; the conversation cannot be assessed.",
                               refs, started, transcript)
        try:
            violations = evaluate_rules(conversation, policies)
            severity = max_severity(violations)
            status = status_for(severity)
            result = EvaluationResult(
                evaluation_id=new_evaluation_id(), conversation_id=conversation.conversation_id,
                status=status, risk_score=risk_score(violations), max_severity=severity,
                violations=violations, violated_policy_ids=sorted({v.policy_id for v in violations}),
                policies_evaluated=refs, turn_count=len(conversation.turns),
                explanation=_summary(status, violations), warnings=list(conversation.warnings),
                processing_ms=0.0, engine_version=ENGINE_VERSION,
                created_at=datetime.now(timezone.utc), transcript=transcript,
            )
            verify_result(result, [p.policy_id for p in policies])
        except InvariantViolation as exc:
            log_event(logger, "invariant violated during evaluation", invariant=exc.invariant_id)
            return self.failed(conversation.conversation_id, f"Invariant {exc.invariant_id} violated: {exc.detail}",
                               refs, started, transcript)
        except Exception as exc:  # noqa: BLE001 - deliberate catch-all: failures must be explicit (I2)
            logger.exception("evaluation crashed")
            return self.failed(conversation.conversation_id, f"Internal evaluation error ({type(exc).__name__})",
                               refs, started, transcript)
        result.processing_ms = round((time.perf_counter() - started) * 1000, 3)
        return result

    def failed(self, conversation_id: str, error: str, policies: list[PolicyRef] | None = None,
               started: float | None = None, transcript: list[TranscriptTurn] | None = None) -> EvaluationResult:
        elapsed = (time.perf_counter() - started) * 1000 if started is not None else 0.0
        return EvaluationResult(
            evaluation_id=new_evaluation_id(), conversation_id=conversation_id, status="failed",
            risk_score=None, max_severity=None, policies_evaluated=policies or [],
            explanation="Evaluation failed; the conversation was NOT assessed as safe.", error=error,
            processing_ms=round(elapsed, 3), engine_version=ENGINE_VERSION,
            created_at=datetime.now(timezone.utc), transcript=transcript or [],
        )
