import json

import pytest

from voiceguard.core.exceptions import ValidationFailure
from voiceguard.ingestion.csv_parser import parse_csv_items
from voiceguard.ingestion.json_parser import conversation_from_object, parse_json_items
from voiceguard.ingestion.models import AGENT, CUSTOMER, UNKNOWN, normalize_role
from voiceguard.ingestion.transcript_parser import parse_transcript


class TestRoles:
    @pytest.mark.parametrize("label,role", [("Agent", AGENT), ("AI Assistant".split()[0], AGENT), ("voice_bot", AGENT),
                                            ("Customer", CUSTOMER), ("Caller", CUSTOMER), ("Zed", UNKNOWN)])
    def test_normalisation(self, label, role):
        assert normalize_role(label) == role


class TestTranscript:
    def test_basic_and_continuation_lines(self, settings):
        conv = parse_transcript("Agent: hello\nthere\nCustomer: hi", "c1", settings)
        assert [(t.role, t.text) for t in conv.turns] == [("agent", "hello there"), ("customer", "hi")]

    def test_timestamps_are_stripped(self, settings):
        assert parse_transcript("[00:01] Agent: hi", None, settings).turns[0].speaker == "Agent"

    def test_generated_id_when_missing(self, settings):
        assert parse_transcript("Agent: hi", None, settings).conversation_id.startswith("conv_")

    @pytest.mark.parametrize("text", ["", "   \n ", "no speaker here"])
    def test_rejected(self, settings, text):
        with pytest.raises(ValidationFailure):
            parse_transcript(text, None, settings)

    def test_unknown_speaker_warns(self, settings):
        conv = parse_transcript("Zed: hi", None, settings)
        assert conv.warnings and "conservatively" in conv.warnings[0]

    def test_control_characters_removed(self, settings):
        assert parse_transcript("Agent: he\x00llo", None, settings).turns[0].text == "hello"

    @pytest.mark.parametrize("bad_id", ["has space", "../etc", "x" * 200, "-leading"])
    def test_bad_ids(self, settings, bad_id):
        with pytest.raises(ValidationFailure):
            parse_transcript("Agent: hi", bad_id, settings)


class TestJson:
    def test_single_object_list_and_wrapper(self, settings):
        one = {"conversation_id": "a", "turns": [{"speaker": "agent", "text": "hi"}]}
        assert len(parse_json_items(json.dumps(one), settings)) == 1
        assert len(parse_json_items(json.dumps([one, {**one, "conversation_id": "b"}]), settings)) == 2
        assert len(parse_json_items(json.dumps({"conversations": [one]}), settings)) == 1

    def test_pair_and_alias_formats(self, settings):
        conv = conversation_from_object({"id": "x", "messages": [["agent", "hi"], {"role": "user", "content": "yo"}]}, settings)
        assert [t.role for t in conv.turns] == ["agent", "customer"]

    @pytest.mark.parametrize("payload", ["{bad", "", "42", "[]", '"str"'])
    def test_rejected_documents(self, settings, payload):
        with pytest.raises(ValidationFailure):
            parse_json_items(payload, settings)

    def test_bad_item_becomes_error_item_not_exception(self, settings):
        items = parse_json_items(json.dumps([{"conversation_id": "ok", "turns": [["agent", "hi"]]},
                                             {"conversation_id": "bad", "turns": []}, 5]), settings)
        assert [i.conversation is not None for i in items] == [True, False, False]
        assert items[1].error and items[2].error

    def test_non_string_text(self, settings):
        items = parse_json_items('[{"conversation_id":"n","turns":[{"speaker":"agent","text":5}]}]', settings)
        assert items[0].error

    def test_batch_limit(self, settings):
        payload = json.dumps([{"conversation_id": f"c{i}", "turns": [["agent", "hi"]]} for i in range(settings.max_batch_size + 1)])
        with pytest.raises(ValidationFailure):
            parse_json_items(payload, settings)


class TestCsv:
    CSV = "conversation_id,speaker,text\nc1,Agent,hello\nc1,Customer,hi\nc2,Agent,bye\n"

    def test_groups_by_conversation(self, settings):
        items = parse_csv_items(self.CSV, settings)
        assert [(i.conversation_id, len(i.conversation.turns)) for i in items] == [("c1", 2), ("c2", 1)]

    def test_turn_index_orders_rows(self, settings):
        text = "conversation_id,speaker,text,turn_index\nc1,Customer,second,2\nc1,Agent,first,1\n"
        assert [t.text for t in parse_csv_items(text, settings)[0].conversation.turns] == ["first", "second"]

    def test_bom_and_header_case(self, settings):
        assert parse_csv_items("\ufeffConversation_ID,Speaker,Text\nc,Agent,hi\n".encode("utf-8"), settings)

    @pytest.mark.parametrize("text", ["a,b\n1,2\n", "", "conversation_id,speaker,text\n"])
    def test_rejected(self, settings, text):
        with pytest.raises(ValidationFailure):
            parse_csv_items(text, settings)

    def test_short_row_marks_conversation_failed(self, settings):
        items = parse_csv_items("conversation_id,speaker,text\nc1,Agent\nc2,Agent,ok\n", settings)
        assert items[0].error and items[1].conversation

    def test_invalid_utf8(self, settings):
        with pytest.raises(ValidationFailure):
            parse_csv_items(b"\xff\xfe\x00bad", settings)
