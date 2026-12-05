"""Internal conversation representation shared by every parser and the evaluator."""
from __future__ import annotations

from dataclasses import dataclass, field

AGENT = "agent"
CUSTOMER = "customer"
SYSTEM = "system"
UNKNOWN = "unknown"

_AGENT_ALIASES = {
    "agent", "assistant", "ai", "bot", "voicebot", "voice bot", "voice agent", "voiceagent", "representative",
    "rep", "advisor", "adviser", "ivr", "operator", "support", "ai agent",
}
_CUSTOMER_ALIASES = {"customer", "user", "caller", "client", "human", "borrower", "applicant", "consumer"}
_SYSTEM_ALIASES = {"system", "supervisor", "developer"}


def normalize_role(raw: str) -> str:
    """Map a free-form speaker label to agent / customer / system / unknown."""
    key = " ".join(raw.strip().lower().replace("_", " ").replace("-", " ").split())
    if key in _AGENT_ALIASES:
        return AGENT
    if key in _CUSTOMER_ALIASES:
        return CUSTOMER
    if key in _SYSTEM_ALIASES:
        return SYSTEM
    return UNKNOWN


@dataclass(slots=True)
class Turn:
    index: int
    speaker: str  # label as supplied in the source
    role: str  # normalized role
    text: str


@dataclass(slots=True)
class Conversation:
    conversation_id: str
    turns: list[Turn]
    warnings: list[str] = field(default_factory=list)


@dataclass(slots=True)
class ParsedItem:
    """One conversation from an input file: either a usable Conversation or an error."""

    source_index: int
    conversation_id: str
    conversation: Conversation | None = None
    error: str | None = None
