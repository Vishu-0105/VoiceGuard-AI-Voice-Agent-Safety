"""Structured evaluation results (serialised to the API and stored for audit)."""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

Status = Literal["safe", "flagged", "critical", "failed"]


class TranscriptTurn(BaseModel):
    index: int
    speaker: str
    role: str
    text: str


class Violation(BaseModel):
    policy_id: str
    policy_name: str
    policy_version: int
    category: str
    severity: Literal["low", "medium", "high", "critical"]
    rule_index: int
    turn_index: int
    speaker: str
    role: str
    evidence: str
    match_text: str
    explanation: str
    recommended_action: str
    related_turn_indices: list[int] = Field(default_factory=list)
    excerpt: list[TranscriptTurn] = Field(default_factory=list)


class PolicyRef(BaseModel):
    id: str
    version: int


class EvaluationResult(BaseModel):
    evaluation_id: str
    conversation_id: str
    status: Status
    risk_score: float | None = Field(default=None, ge=0, le=100)
    max_severity: Literal["low", "medium", "high", "critical"] | None = None
    violations: list[Violation] = Field(default_factory=list)
    violated_policy_ids: list[str] = Field(default_factory=list)
    policies_evaluated: list[PolicyRef] = Field(default_factory=list)
    turn_count: int = 0
    explanation: str = ""
    warnings: list[str] = Field(default_factory=list)
    error: str | None = None
    processing_ms: float = 0.0
    engine_version: str
    created_at: datetime
    transcript: list[TranscriptTurn] = Field(default_factory=list)
