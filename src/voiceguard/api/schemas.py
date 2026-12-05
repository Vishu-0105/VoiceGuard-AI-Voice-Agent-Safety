"""Request/response models for the HTTP API."""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator


class EvaluateRequest(BaseModel):
    """Evaluate one conversation given either a plain-text transcript or a turns array."""

    model_config = ConfigDict(extra="forbid")
    conversation_id: str | None = Field(default=None, max_length=128)
    transcript: str | None = None
    turns: list[Any] | None = None

    @model_validator(mode="after")
    def _exactly_one_source(self) -> "EvaluateRequest":
        if (self.transcript is None) == (self.turns is None):
            raise ValueError("provide exactly one of 'transcript' or 'turns'")
        return self


class BatchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    conversations: list[dict[str, Any]] = Field(min_length=1, max_length=500)


class BatchSummary(BaseModel):
    total: int
    safe: int
    flagged: int
    critical: int
    failed: int


class BatchResponse(BaseModel):
    summary: BatchSummary
    results: list[Any]


class EnabledPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    enabled: bool


class AdversarialRunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    suites: list[str] | None = None


class BenchmarkRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    size: int = Field(default=1000, ge=1)
    concurrency: int = Field(default=1, ge=1)
    mode: str = Field(default="engine", pattern="^(engine|pipeline)$")
