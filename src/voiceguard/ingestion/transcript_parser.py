"""Parse plain-text transcripts of the form 'Speaker: text' (one turn per line)."""
from __future__ import annotations

import re

from voiceguard.core.config import Settings
from voiceguard.core.exceptions import ValidationFailure
from voiceguard.ingestion.models import Conversation
from voiceguard.ingestion.validation import build_conversation

_LINE = re.compile(r"^\s*(?:\[[^\]]{0,20}\]\s*)?([A-Za-z][A-Za-z0-9 _.\-]{0,31}?)\s*:\s*(.*)$")


def parse_transcript(text: str, conversation_id: str | None, settings: Settings) -> Conversation:
    """Lines without a 'Speaker:' prefix continue the previous turn.

    A transcript whose first non-empty line has no speaker prefix is rejected because
    attributing text to nobody would defeat speaker-aware evaluation.
    """
    if not isinstance(text, str):
        raise ValidationFailure("transcript must be a string")
    raw_turns: list[tuple[str, str]] = []
    for line in text.splitlines():
        if not line.strip():
            continue
        match = _LINE.match(line)
        if match:
            raw_turns.append((match.group(1), match.group(2)))
        elif raw_turns:
            speaker, previous = raw_turns[-1]
            raw_turns[-1] = (speaker, previous + " " + line.strip())
        else:
            raise ValidationFailure("transcript must start with a 'Speaker: text' line")
    return build_conversation(conversation_id, raw_turns, settings)
