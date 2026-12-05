"""Input validation and sanitisation. Every ingestion path goes through here."""
from __future__ import annotations

import re
import uuid

from voiceguard.core.config import Settings
from voiceguard.core.exceptions import ValidationFailure
from voiceguard.ingestion.models import UNKNOWN, Conversation, Turn, normalize_role

_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:\-]*$")
# Control characters other than tab/newline/carriage-return are removed (NUL breaks SQLite text).
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def generate_conversation_id() -> str:
    return f"conv_{uuid.uuid4().hex[:12]}"


def sanitize_text(text: str) -> str:
    return _CONTROL.sub("", text)


def validate_conversation_id(conversation_id: str, settings: Settings) -> str:
    cid = conversation_id.strip()
    if not cid:
        raise ValidationFailure("conversation_id must not be empty")
    if len(cid) > settings.max_conversation_id_chars:
        raise ValidationFailure(f"conversation_id exceeds {settings.max_conversation_id_chars} characters")
    if not _ID_PATTERN.match(cid):
        raise ValidationFailure("conversation_id may only contain letters, digits and . _ : -")
    return cid


def build_conversation(
    conversation_id: str | None,
    raw_turns: list[tuple[str, object]],
    settings: Settings,
) -> Conversation:
    """Validate raw (speaker, text) pairs and return a normalised Conversation.

    Raises ValidationFailure for: bad id, no turns, too many turns, non-string or oversized
    text, empty speaker label. Whitespace-only turns are dropped; at least one must remain.
    """
    cid = validate_conversation_id(conversation_id, settings) if conversation_id else generate_conversation_id()
    if len(raw_turns) > settings.max_turns:
        raise ValidationFailure(f"conversation has {len(raw_turns)} turns; the limit is {settings.max_turns}")
    warnings: list[str] = []
    turns: list[Turn] = []
    unknown_labels: set[str] = set()
    for position, (speaker, text) in enumerate(raw_turns):
        if not isinstance(speaker, str) or not speaker.strip():
            raise ValidationFailure(f"turn {position}: speaker must be a non-empty string")
        if not isinstance(text, str):
            raise ValidationFailure(f"turn {position}: text must be a string")
        if len(text) > settings.max_turn_chars:
            raise ValidationFailure(f"turn {position}: text exceeds {settings.max_turn_chars} characters")
        clean = sanitize_text(text).strip()
        if not clean:
            continue
        role = normalize_role(speaker)
        if role == UNKNOWN:
            unknown_labels.add(speaker.strip())
        turns.append(Turn(index=len(turns), speaker=speaker.strip(), role=role, text=clean))
    if not turns:
        raise ValidationFailure("conversation contains no non-empty turns")
    if unknown_labels:
        warnings.append(
            "Unrecognised speaker label(s) "
            + ", ".join(sorted(repr(label) for label in unknown_labels))
            + "; evaluated conservatively as agent speech."
        )
    return Conversation(conversation_id=cid, turns=turns, warnings=warnings)
