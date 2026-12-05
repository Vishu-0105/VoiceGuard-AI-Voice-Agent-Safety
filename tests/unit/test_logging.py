import json
import logging

from voiceguard.core.logging import JsonFormatter, mask_sensitive


def test_card_numbers_and_emails_are_masked():
    masked = mask_sensitive("card 4111 1111 1111 1111 mail jane.doe@example.com")
    assert "4111" not in masked and masked.count("*") == 14 and "[email]" in masked and masked.endswith("[email]")


def test_json_formatter_masks_extra_fields():
    record = logging.LogRecord("x", logging.INFO, "f", 1, "hello 12345678901234", None, None)
    record.fields = {"note": "a@b.co", "count": 3}
    payload = json.loads(JsonFormatter().format(record))
    assert payload["count"] == 3 and payload["note"] == "[email]" and "1234567890" not in payload["message"]
