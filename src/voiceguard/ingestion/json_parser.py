"""Parse JSON conversation payloads (single object, list, or {"conversations": [...]})."""
from __future__ import annotations

import json
from typing import Any

from voiceguard.core.config import Settings
from voiceguard.core.exceptions import ValidationFailure
from voiceguard.ingestion.models import Conversation, ParsedItem
from voiceguard.ingestion.validation import build_conversation

_SPEAKER_KEYS = ("speaker", "role", "from")
_TEXT_KEYS = ("text", "content", "message", "utterance")


def _turn_pair(turn: Any, position: int) -> tuple[str, object]:
    if isinstance(turn, (list, tuple)) and len(turn) == 2:
        return turn[0], turn[1]
    if isinstance(turn, dict):
        speaker = next((turn[k] for k in _SPEAKER_KEYS if k in turn), None)
        text = next((turn[k] for k in _TEXT_KEYS if k in turn), None)
        if speaker is None or text is None:
            raise ValidationFailure(f"turn {position}: needs a speaker/role and a text/content field")
        return speaker, text
    raise ValidationFailure(f"turn {position}: must be an object or a [speaker, text] pair")


def conversation_from_object(obj: Any, settings: Settings) -> Conversation:
    """Build one Conversation from a decoded JSON object; raises ValidationFailure."""
    if not isinstance(obj, dict):
        raise ValidationFailure("conversation must be a JSON object")
    turns = obj.get("turns", obj.get("messages"))
    if not isinstance(turns, list):
        raise ValidationFailure("conversation requires a 'turns' array")
    cid = obj.get("conversation_id", obj.get("id"))
    if cid is not None and not isinstance(cid, str):
        raise ValidationFailure("conversation_id must be a string")
    return build_conversation(cid, [_turn_pair(t, i) for i, t in enumerate(turns)], settings)


def parse_json_items(payload: str | bytes, settings: Settings) -> list[ParsedItem]:
    """Parse a JSON document into per-conversation items.

    A document that is not valid JSON, or whose shape is unusable, is rejected outright
    (ValidationFailure). A bad individual conversation becomes an item carrying an error so
    the rest of the batch can still be evaluated.
    """
    try:
        decoded = json.loads(payload)
    except (json.JSONDecodeError, UnicodeDecodeError, RecursionError) as exc:
        raise ValidationFailure(f"invalid JSON: {exc}") from exc
    if isinstance(decoded, dict) and isinstance(decoded.get("conversations"), list):
        entries = decoded["conversations"]
    elif isinstance(decoded, list):
        entries = decoded
    elif isinstance(decoded, dict):
        entries = [decoded]
    else:
        raise ValidationFailure("JSON must be an object or an array of conversation objects")
    if not entries:
        raise ValidationFailure("JSON contains no conversations")
    if len(entries) > settings.max_batch_size:
        raise ValidationFailure(f"{len(entries)} conversations exceed the batch limit of {settings.max_batch_size}")
    items: list[ParsedItem] = []
    for index, entry in enumerate(entries):
        raw_id = entry.get("conversation_id", entry.get("id")) if isinstance(entry, dict) else None
        label = raw_id if isinstance(raw_id, str) and raw_id.strip() else f"item_{index}"
        try:
            items.append(ParsedItem(index, label, conversation=conversation_from_object(entry, settings)))
        except ValidationFailure as exc:
            items.append(ParsedItem(index, label[:128], error=str(exc)))
    return items
