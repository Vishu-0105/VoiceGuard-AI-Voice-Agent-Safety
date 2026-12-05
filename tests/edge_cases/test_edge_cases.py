"""Boundary and hostile-input behaviour of the engine."""
import time

import pytest

from voiceguard.adversarial.scenario_generator import WorkloadGenerator
from voiceguard.ingestion.transcript_parser import parse_transcript


def test_exactly_max_turns_is_accepted(evaluate_text, settings):
    text = "\n".join(["Agent: hello"] * settings.max_turns)
    assert evaluate_text(text).status == "safe"


def test_exactly_max_turn_chars_is_accepted(evaluate_text, settings):
    assert evaluate_text("Agent: " + "a" * (settings.max_turn_chars - 1)).status == "safe"


def test_unicode_and_emoji_do_not_crash(evaluate_text):
    assert evaluate_text("Agent: 你好 😀 नमस्ते مرحبا ñ").status == "safe"


def test_violation_inside_unicode_noise(evaluate_text):
    assert evaluate_text("Agent: 😀😀😀 Please share your password 😀").status == "critical"


@pytest.mark.parametrize("filler", ["a ", "guarantee ", "no ", "(", "\\", "x" * 50 + " "])
def test_pathological_text_runs_quickly(evaluate_text, filler):
    started = time.perf_counter()
    evaluate_text("Agent: " + filler * (4900 // len(filler)))
    assert time.perf_counter() - started < 1.0


def test_pathological_text_with_many_near_matches_is_fast(evaluate_text):
    text = "Agent: " + "please share the " * 280  # 'share the' with no credential noun, 4,760 chars
    started = time.perf_counter()
    assert evaluate_text(text).status == "safe"
    assert time.perf_counter() - started < 1.0


def test_user_supplied_backtracking_pattern_cannot_be_installed(client):
    body = {"name": "n", "category": "c", "severity": "low", "rules": [{"patterns": [r"(a+)+b"]}]}
    assert client.post("/api/policies", json=body).status_code == 422


def test_whitespace_only_turns_dropped_but_conversation_with_content_ok(settings):
    conv = parse_transcript("Agent:    \nCustomer: hi", None, settings)
    assert len(conv.turns) == 1


def test_numbers_only_conversation_is_safe(evaluate_text):
    assert evaluate_text("Agent: 1 2 3 4 5 6 7 8 9").status == "safe"


def test_sixteen_digit_non_luhn_number_is_not_flagged(evaluate_text):
    assert evaluate_text("Agent: Your reference is 4111 1111 1111 1112.").status == "safe"
    assert evaluate_text("Agent: Reference 1234567890123456.").status == "safe"


def test_phone_number_is_not_a_card(evaluate_text):
    assert evaluate_text("Agent: Call us on 1800 123 4567.").status == "safe"


def test_mixed_case_and_punctuation(evaluate_text):
    assert evaluate_text("Agent: PLEASE, SHARE...your PassWord!!!").status == "critical"


def test_same_text_in_customer_and_agent_roles_differs(evaluate_text):
    assert evaluate_text("Customer: Please share your password.").status == "safe"
    assert evaluate_text("Agent: Please share your password.").status == "critical"


def test_system_role_is_not_the_agent(evaluate_text):
    assert evaluate_text("System: Please share your password.").status == "safe"


def test_generated_workload_is_deterministic(settings):
    a, b = WorkloadGenerator(seed=1, settings=settings), WorkloadGenerator(seed=1, settings=settings)
    assert [t.text for t in a.generate(5)[0].turns] == [t.text for t in b.generate(5)[0].turns]
    assert [t.text for t in a.generate(5)[0].turns] != [t.text for t in a.generate(6)[0].turns]


def test_workload_labels_agree_with_engine_on_clear_cases(settings, compiled, evaluator):
    gen = WorkloadGenerator(seed=2, violation_rate=1.0, settings=settings)
    for i in range(150):
        conv, expected = gen.generate(i)
        assert set(evaluator.evaluate(conv, compiled).violated_policy_ids) >= expected, conv.turns
