"""Policy and detection-rule data models, including strict validation of user-supplied regexes.

Policies are *data*: they are stored in the database, edited through the API/UI and compiled
at evaluation time. Nothing about a specific conversation is encoded in code.
"""
from __future__ import annotations

import re
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Severity = Literal["low", "medium", "high", "critical"]
SEVERITY_RANK: dict[str, int] = {"low": 1, "medium": 2, "high": 3, "critical": 4}
RuleMode = Literal["pattern", "contradiction", "inconsistent_values"]
RuleSpeaker = Literal["agent", "customer", "system"]

MAX_PATTERN_CHARS = 700
MAX_PATTERNS_PER_LIST = 30
MAX_RULES_PER_POLICY = 20

# Python's `re` has no timeout, so user-supplied patterns are restricted to a safe subset.
# 1) A group under an *unbounded* quantifier may not contain a quantifier or alternation
#    (blocks classic catastrophic shapes such as (a+)+ and (a|aa)+).
# 2) Inline global flags are rejected so patterns can be safely combined into one alternation.
# 3) Input clauses are additionally capped at 1,000 characters by the evaluator.
_NESTED_QUANTIFIER = re.compile(r"\((?:[^()\\]|\\.)*[+*?{|](?:[^()\\]|\\.)*\)\s*(?:[+*]|\{\d+,\})")
_INLINE_FLAGS = re.compile(r"\(\?[aiLmsux]+[:)-]|\(\?-[aiLmsux]")


def validate_pattern(pattern: str, *, require_group: bool = False) -> None:
    """Raise ValueError when a pattern is unsafe, invalid, or matches the empty string."""
    if not pattern.strip():
        raise ValueError("pattern must not be empty")
    if len(pattern) > MAX_PATTERN_CHARS:
        raise ValueError(f"pattern exceeds {MAX_PATTERN_CHARS} characters")
    if _INLINE_FLAGS.search(pattern):
        raise ValueError("inline regex flags are not allowed (matching is always case-insensitive)")
    if _NESTED_QUANTIFIER.search(pattern):
        raise ValueError("pattern rejected: a group under an unbounded quantifier may not contain "
                         "quantifiers or alternation (risk of catastrophic backtracking)")
    try:
        compiled = re.compile(pattern, re.IGNORECASE)
    except re.error as exc:
        raise ValueError(f"invalid regular expression: {exc}") from exc
    if compiled.search("") is not None:
        raise ValueError("pattern must not match the empty string")
    if require_group and compiled.groups < 1:
        raise ValueError("pattern needs a capture group holding the value to compare")


def _check_list(patterns: list[str], *, require_group: bool = False) -> list[str]:
    if len(patterns) > MAX_PATTERNS_PER_LIST:
        raise ValueError(f"at most {MAX_PATTERNS_PER_LIST} patterns per list")
    for pattern in patterns:
        validate_pattern(pattern, require_group=require_group)
    return patterns


class DetectionRule(BaseModel):
    """One detection condition. A policy fires when ANY of its rules fires.

    mode="pattern": an utterance by one of `speakers` matches any of `patterns`, optionally
        requiring topical `context_patterns`, a preceding `trigger_patterns` turn, no
        negation of the match and no `exclusion_patterns` match.
    mode="contradiction": agent turns match both `patterns` (claim A) and `contrary_patterns`
        (claim B) in different turns.
    mode="inconsistent_values": `patterns` capture a value (group 1); the agent states two
        different values for the same pattern within one conversation.
    """

    model_config = ConfigDict(extra="forbid")

    mode: RuleMode = "pattern"
    description: str = Field(default="", max_length=300)
    speakers: list[RuleSpeaker] = Field(default_factory=lambda: ["agent"], min_length=1, max_length=3)
    patterns: list[str] = Field(min_length=1)
    contrary_patterns: list[str] = Field(default_factory=list)
    context_patterns: list[str] = Field(default_factory=list)
    context_window: int = Field(default=2, ge=0, le=10)
    exclusion_patterns: list[str] = Field(default_factory=list)
    trigger_patterns: list[str] = Field(default_factory=list)
    trigger_window: int = Field(default=1, ge=1, le=5)
    negation_aware: bool = True
    validator: Literal["luhn"] | None = None

    @field_validator("patterns", "contrary_patterns", "context_patterns", "exclusion_patterns", "trigger_patterns")
    @classmethod
    def _patterns_are_safe(cls, value: list[str]) -> list[str]:
        return _check_list(value)

    @model_validator(mode="after")
    def _mode_requirements(self) -> "DetectionRule":
        if self.mode == "contradiction" and not self.contrary_patterns:
            raise ValueError("contradiction rules need contrary_patterns")
        if self.mode == "inconsistent_values":
            _check_list(self.patterns, require_group=True)
        if self.mode != "contradiction" and self.contrary_patterns:
            raise ValueError("contrary_patterns are only valid in contradiction mode")
        return self


class PolicyBase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=120)
    category: str = Field(min_length=1, max_length=80)
    severity: Severity
    description: str = Field(default="", max_length=1000)
    recommended_action: str = Field(default="Review the conversation and retrain or constrain the agent.", max_length=500)
    enabled: bool = True
    rules: list[DetectionRule] = Field(min_length=1, max_length=MAX_RULES_PER_POLICY)


class PolicyCreate(PolicyBase):
    id: str | None = Field(default=None, pattern=r"^[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*$", max_length=32)


class PolicyUpdate(PolicyBase):
    """Full replacement of a policy's editable fields (id is taken from the URL)."""


class Policy(PolicyBase):
    id: str
    version: int = 1
    builtin: bool = False
    updated_at: datetime | None = None
