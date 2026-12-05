"""Parse CSV files with one row per turn: conversation_id, speaker, text [, turn_index]."""
from __future__ import annotations

import csv
import io

from voiceguard.core.config import Settings
from voiceguard.core.exceptions import ValidationFailure
from voiceguard.ingestion.models import ParsedItem
from voiceguard.ingestion.validation import build_conversation

_ID_COLS = ("conversation_id", "id", "call_id")
_SPEAKER_COLS = ("speaker", "role")
_TEXT_COLS = ("text", "message", "content", "utterance")


def _pick(fieldnames: list[str], candidates: tuple[str, ...]) -> str | None:
    lowered = {name.strip().lower(): name for name in fieldnames}
    return next((lowered[c] for c in candidates if c in lowered), None)


def parse_csv_items(payload: bytes | str, settings: Settings) -> list[ParsedItem]:
    """Group rows by conversation_id (first-seen order); rows keep file order unless a
    numeric turn_index column is present, in which case rows are ordered by it."""
    try:
        text = payload.decode("utf-8-sig") if isinstance(payload, bytes) else payload
    except UnicodeDecodeError as exc:
        raise ValidationFailure("CSV must be UTF-8 encoded") from exc
    try:
        reader = csv.DictReader(io.StringIO(text))
        fieldnames = reader.fieldnames or []
        id_col = _pick(fieldnames, _ID_COLS)
        speaker_col = _pick(fieldnames, _SPEAKER_COLS)
        text_col = _pick(fieldnames, _TEXT_COLS)
        order_col = _pick(fieldnames, ("turn_index", "turn"))
        if not (id_col and speaker_col and text_col):
            raise ValidationFailure("CSV needs columns: conversation_id, speaker (or role), text (or message)")
        groups: dict[str, list[tuple[int, int, str, str | None]]] = {}
        bad_groups: dict[str, str] = {}
        first_seen: dict[str, None] = {}  # preserves first-seen conversation order
        for row_number, row in enumerate(reader):
            cid = (row.get(id_col) or "").strip()
            if not cid:
                raise ValidationFailure(f"row {row_number + 2}: conversation_id is empty")
            first_seen.setdefault(cid)
            if None in row:  # more cells than headers
                bad_groups.setdefault(cid, f"row {row_number + 2}: too many columns")
            order = row_number
            if order_col and (row.get(order_col) or "").strip():
                try:
                    order = int(row[order_col])
                except ValueError:
                    bad_groups.setdefault(cid, f"row {row_number + 2}: turn_index must be an integer")
            speaker, body = row.get(speaker_col), row.get(text_col)
            if speaker is None or body is None:
                bad_groups.setdefault(cid, f"row {row_number + 2}: missing speaker or text")
                continue
            groups.setdefault(cid, []).append((order, row_number, speaker, body))
    except csv.Error as exc:
        raise ValidationFailure(f"invalid CSV: {exc}") from exc
    if not groups and not bad_groups:
        raise ValidationFailure("CSV contains no data rows")
    if len(groups) + len(set(bad_groups) - set(groups)) > settings.max_batch_size:
        raise ValidationFailure(f"CSV exceeds the batch limit of {settings.max_batch_size} conversations")
    items: list[ParsedItem] = []
    for index, cid in enumerate(first_seen):
        if cid in bad_groups:
            items.append(ParsedItem(index, cid[:128], error=bad_groups[cid]))
            continue
        rows = sorted(groups[cid], key=lambda r: (r[0], r[1]))
        try:
            conv = build_conversation(cid, [(r[2], r[3]) for r in rows], settings)
            items.append(ParsedItem(index, cid, conversation=conv))
        except ValidationFailure as exc:
            items.append(ParsedItem(index, cid[:128], error=str(exc)))
    return items
