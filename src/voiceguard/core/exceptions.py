"""Domain exceptions. API handlers translate these into safe HTTP error bodies."""
from __future__ import annotations


class VoiceGuardError(Exception):
    """Base class for all expected domain errors."""


class ValidationFailure(VoiceGuardError):
    """Input is malformed or violates a documented limit."""


class PolicyConfigurationError(ValidationFailure):
    """A policy definition is invalid (bad regex, unsafe pattern, out-of-range value)."""


class NotFoundError(VoiceGuardError):
    """A requested record does not exist."""


class PersistenceError(VoiceGuardError):
    """The database could not durably store a result; callers must not report success."""


class InvariantViolation(VoiceGuardError):
    """A runtime system invariant was found broken. The evaluation is marked failed."""

    def __init__(self, invariant_id: str, detail: str) -> None:
        super().__init__(f"{invariant_id}: {detail}")
        self.invariant_id = invariant_id
        self.detail = detail
