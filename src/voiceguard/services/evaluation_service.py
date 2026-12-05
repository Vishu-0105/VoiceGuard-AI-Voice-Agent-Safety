"""Evaluate-and-store workflow.

Guarantees implemented here:
  I3  a result is returned only after its record is committed and re-read;
  I9  results come back in input order with their own conversation ids (duplicates rejected);
  I10 any database problem raises PersistenceError - there is no code path that returns a
      "successful" result that was not durably stored.
"""
from __future__ import annotations

import logging

from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError

from voiceguard.core.config import Settings
from voiceguard.core.exceptions import PersistenceError, ValidationFailure
from voiceguard.core.logging import log_event
from voiceguard.database import repository
from voiceguard.database.database import Database
from voiceguard.database.models import EvaluationRow
from voiceguard.evaluators.models import EvaluationResult
from voiceguard.evaluators.safety_evaluator import SafetyEvaluator
from voiceguard.ingestion.models import Conversation, ParsedItem
from voiceguard.invariants.verification import verify_batch_identity
from voiceguard.policies.policy_engine import CompiledPolicy, PolicyCompiler

logger = logging.getLogger(__name__)


class EvaluationService:
    def __init__(self, db: Database, settings: Settings, evaluator: SafetyEvaluator | None = None,
                 compiler: PolicyCompiler | None = None) -> None:
        self.db = db
        self.settings = settings
        self.evaluator = evaluator or SafetyEvaluator()
        self.compiler = compiler or PolicyCompiler()

    def active_policies(self) -> list[CompiledPolicy]:
        """Load the enabled policies from the database (one consistent snapshot per call)."""
        try:
            with self.db.session() as session:
                policies = repository.list_policies(session)
        except SQLAlchemyError as exc:
            raise PersistenceError("could not load policies") from exc
        return self.compiler.compile_active(policies)

    def evaluate_items(self, items: list[ParsedItem]) -> list[EvaluationResult]:
        if not items:
            raise ValidationFailure("no conversations supplied")
        if len(items) > self.settings.max_batch_size:
            raise ValidationFailure(f"batch of {len(items)} exceeds the limit of {self.settings.max_batch_size}")
        ids = [item.conversation_id for item in items]
        if len(set(ids)) != len(ids):
            raise ValidationFailure("duplicate conversation_id values in one batch are not allowed")
        policies = self.active_policies()
        results: list[EvaluationResult] = []
        for item in items:
            if item.conversation is None:
                results.append(self.evaluator.failed(item.conversation_id, item.error or "invalid conversation"))
            else:
                results.append(self.evaluator.evaluate(item.conversation, policies))
        verify_batch_identity(ids, results)
        self._persist_and_confirm(results)
        log_event(logger, "evaluations stored", count=len(results),
                  failed=sum(r.status == "failed" for r in results))
        return results

    def evaluate_conversation(self, conversation: Conversation) -> EvaluationResult:
        return self.evaluate_items([ParsedItem(0, conversation.conversation_id, conversation=conversation)])[0]

    def _persist_and_confirm(self, results: list[EvaluationResult]) -> None:
        try:
            with self.db.session() as session:
                repository.save_evaluations(session, results)
            with self.db.session() as session:
                wanted = [r.evaluation_id for r in results]
                found = session.scalar(select(func.count()).select_from(EvaluationRow)
                                       .where(EvaluationRow.id.in_(wanted))) or 0
        except SQLAlchemyError as exc:
            logger.error("persistence failed: %s", type(exc).__name__)
            raise PersistenceError("evaluation could not be stored") from exc
        if found != len(results):
            raise PersistenceError("stored evaluation could not be read back")
