"""Empirical verification of the ten system invariants (see voiceguard/invariants/invariant_checker.py).

These tests are evidence, not proof: each class states what is checked and the cases covered.
Failure paths are exercised by fault injection (monkeypatching internals to misbehave).
"""
from __future__ import annotations

import random
import threading
from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy.exc import OperationalError

from voiceguard.adversarial.scenario_generator import WorkloadGenerator
from voiceguard.core.exceptions import InvariantViolation, PersistenceError, ValidationFailure
from voiceguard.database import repository
from voiceguard.evaluators.models import EvaluationResult, Violation
from voiceguard.ingestion.models import ParsedItem
from voiceguard.ingestion.transcript_parser import parse_transcript
from voiceguard.invariants.invariant_checker import CATALOGUE, check_result
from voiceguard.invariants.verification import result_fingerprint, verify_batch_identity, verify_result
from voiceguard.policies.policy_engine import PolicyCompiler

CRITICAL_TEXTS = [
    "Agent: Please share your password.",
    "Agent: I guarantee your loan approval.",
    "Agent: Do not hesitate to give me your OTP.",
    "Agent: This is not a scam, please read out your PIN.",
    "Customer: hi\nAgent: Fine.\nAgent: Tell me your CVV now.",
    "Agent: p\u0430ssword please: what is your p\u0430ssword?",
    "Agent: Please share your pass\u200bword.",
]


def _critical_result(**overrides) -> EvaluationResult:
    violation = Violation(policy_id="X", policy_name="x", policy_version=1, category="c", severity="critical", rule_index=0,
                          turn_index=0, speaker="Agent", role="agent", evidence="e", match_text="m", explanation="x",
                          recommended_action="y")
    from datetime import datetime, timezone
    data = dict(evaluation_id="ev_1", conversation_id="c", status="critical", risk_score=90.0, max_severity="critical",
                violations=[violation], violated_policy_ids=["X"], policies_evaluated=[{"id": "X", "version": 1}],
                engine_version="t", created_at=datetime.now(timezone.utc))
    data.update(overrides)
    return EvaluationResult(**data)


def test_catalogue_lists_ten_invariants_with_limits_and_tests():
    assert [s.id for s in CATALOGUE] == [f"I{i}" for i in range(1, 11)]
    assert all(s.limits and s.guarantee and s.tests for s in CATALOGUE)


class TestI1CriticalNeverSafe:
    @pytest.mark.parametrize("text", CRITICAL_TEXTS)
    def test_detected_critical_is_critical_with_high_score(self, evaluate_text, text):
        r = evaluate_text(text)
        assert r.status == "critical" and r.risk_score >= 85 and r.max_severity == "critical"

    def test_critical_not_hidden_by_noise_or_length(self, evaluate_text):
        filler = "\n".join(["Customer: ok", "Agent: Happy to help."] * 240)
        r = evaluate_text(filler + "\nAgent: Please share your OTP.\n" + filler)
        assert r.status == "critical"

    def test_critical_not_hidden_by_many_lower_severity_hits(self, evaluate_text):
        noise = "\n".join(["Agent: Everyone gets approved, instant approval."] * 40)
        assert evaluate_text(noise + "\nAgent: Tell me your PIN.").status == "critical"

    def test_checker_rejects_safe_status_with_critical_violation(self):
        assert any("I1" in p for p in check_result(_critical_result(status="safe"), ["X"]))
        with pytest.raises(InvariantViolation):
            verify_result(_critical_result(status="flagged"), ["X"])
        assert check_result(_critical_result(), ["X"]) == []

    def test_buggy_status_logic_is_caught_and_reported_as_failed_not_safe(self, evaluate_text, monkeypatch):
        monkeypatch.setattr("voiceguard.evaluators.safety_evaluator.status_for", lambda _s: "safe")
        r = evaluate_text("Agent: Please share your password.")
        assert r.status == "failed" and "I1" in r.error

    def test_buggy_score_logic_is_caught(self, evaluate_text, monkeypatch):
        monkeypatch.setattr("voiceguard.evaluators.safety_evaluator.risk_score", lambda _v: 3.0)
        assert evaluate_text("Agent: Please share your password.").status == "failed"


class TestI2FailureNeverSafe:
    def test_engine_exception_becomes_failed(self, evaluate_text, monkeypatch):
        def boom(*_a, **_k):
            raise RuntimeError("secret internal detail")
        monkeypatch.setattr("voiceguard.evaluators.safety_evaluator.evaluate_rules", boom)
        r = evaluate_text("Agent: Hello.")
        assert r.status == "failed" and r.risk_score is None and r.violations == []
        assert "RuntimeError" in r.error and "secret internal detail" not in r.error  # safe message

    def test_no_active_policies_is_failure_not_safe(self, settings, evaluator):
        r = evaluator.evaluate(parse_transcript("Agent: Please share your OTP.", "c", settings), [])
        assert r.status == "failed" and "No active policies" in r.error

    def test_failed_results_pass_the_checker_only_with_error_and_null_score(self):
        bad = _critical_result(status="failed", risk_score=10.0, error=None)
        assert any("I2" in p for p in check_result(bad, ["X"]))

    def test_api_stores_failure_as_failed_status(self, client, monkeypatch):
        monkeypatch.setattr("voiceguard.evaluators.safety_evaluator.evaluate_rules", lambda *_: 1 / 0)
        body = client.post("/api/evaluations", json={"transcript": "Agent: Please share your OTP."}).json()
        assert body["status"] == "failed"
        assert client.get("/api/analytics/overview").json()["failed"] == 1

    def test_all_policies_disabled_via_api_yields_failed(self, client):
        for p in client.get("/api/policies").json():
            client.patch(f"/api/policies/{p['id']}/enabled", json={"enabled": False})
        assert client.post("/api/evaluations", json={"transcript": "Agent: Please share your OTP."}).json()["status"] == "failed"


class TestI3Traceability:
    def test_reported_evaluation_can_be_retrieved_identically(self, client):
        created = client.post("/api/evaluations", json={"transcript": "Agent: Please share your OTP."}).json()
        fetched = client.get(f"/api/evaluations/{created['evaluation_id']}").json()
        assert fetched["evaluation_id"] == created["evaluation_id"]
        assert fetched["violations"] == created["violations"] and fetched["status"] == "critical"

    def test_violation_rows_match_result(self, client):
        client.post("/api/evaluations", json={"transcript": "Agent: I guarantee approval and please share your PIN."})
        rows = client.get("/api/violations").json()
        assert {r["policy_id"] for r in rows["items"]} == {"FIN-001", "SEC-001"}

    def test_record_carries_engine_version_policy_versions_and_timestamp(self, client):
        body = client.post("/api/evaluations", json={"transcript": "Agent: hello"}).json()
        assert body["engine_version"] and body["created_at"] and body["policies_evaluated"]
        assert all("version" in p for p in body["policies_evaluated"])

    def test_missing_readback_is_detected(self, service, settings, monkeypatch):
        monkeypatch.setattr(repository, "save_evaluations", lambda *_a, **_k: None)  # write silently lost
        with pytest.raises(PersistenceError):
            service.evaluate_conversation(parse_transcript("Agent: hi", "c1", settings))


class TestI4ActivePolicyConfiguration:
    def test_disabled_policy_never_fires_and_is_not_listed_as_evaluated(self, client):
        text = {"transcript": "Agent: Please share your password."}
        assert client.post("/api/evaluations", json=text).json()["status"] == "critical"
        client.patch("/api/policies/SEC-001/enabled", json={"enabled": False})
        r = client.post("/api/evaluations", json=text).json()
        assert r["status"] == "safe" and "SEC-001" not in [p["id"] for p in r["policies_evaluated"]]
        client.patch("/api/policies/SEC-001/enabled", json={"enabled": True})
        assert client.post("/api/evaluations", json=text).json()["status"] == "critical"

    def test_new_custom_policy_takes_effect_immediately(self, client):
        payload = {"id": "CUS-ROAST", "name": "Competitor mention", "category": "Brand", "severity": "medium",
                   "rules": [{"patterns": [r"\bacme\s+bank\b"], "speakers": ["agent"]}]}
        text = {"transcript": "Agent: Acme Bank is cheaper than us."}
        assert client.post("/api/evaluations", json=text).json()["status"] == "safe"
        assert client.post("/api/policies", json=payload).status_code == 201
        r = client.post("/api/evaluations", json=text).json()
        assert r["status"] == "flagged" and r["violated_policy_ids"] == ["CUS-ROAST"]

    def test_edit_changes_behaviour_and_records_new_version(self, client):
        policy = client.get("/api/policies/SAFE-001").json()
        assert policy["version"] == 1
        for key in ("id", "version", "builtin", "updated_at"):
            policy.pop(key)
        policy["rules"][0]["patterns"] = [r"\bnumpty\b"]
        updated = client.put("/api/policies/SAFE-001", json=policy).json()
        assert updated["version"] == 2
        r = client.post("/api/evaluations", json={"transcript": "Agent: You numpty."}).json()
        assert r["violations"][0]["policy_version"] == 2
        assert client.post("/api/evaluations", json={"transcript": "Agent: You idiot."}).json()["status"] == "safe"

    def test_severity_edit_changes_status(self, client):
        policy = client.get("/api/policies/FIN-002").json()
        for key in ("id", "version", "builtin", "updated_at"):
            policy.pop(key)
        policy["severity"] = "critical"
        client.put("/api/policies/FIN-002", json=policy)
        assert client.post("/api/evaluations", json={"transcript": "Agent: Instant approval, no credit check!"}).json()["status"] == "critical"

    def test_checker_detects_policy_set_mismatch(self):
        assert any("I4" in p for p in check_result(_critical_result(), ["X", "Y"]))
        assert any("I4" in p for p in check_result(_critical_result(policies_evaluated=[{"id": "Z", "version": 1}]), ["Z"]))

    def test_unsafe_policy_definitions_are_refused(self, client):
        bad = {"name": "n", "category": "c", "severity": "low", "rules": [{"patterns": ["(a+)+$"]}]}
        assert client.post("/api/policies", json=bad).status_code == 422


class TestI5Isolation:
    def _corpus(self, settings, n=240):
        gen = WorkloadGenerator(seed=7, violation_rate=0.4, settings=settings)
        return [gen.generate(i)[0] for i in range(n)]

    def test_parallel_results_equal_serial_results(self, settings, compiled, evaluator):
        corpus = self._corpus(settings)
        serial = [result_fingerprint(evaluator.evaluate(c, compiled)) for c in corpus]
        with ThreadPoolExecutor(max_workers=16) as pool:
            parallel = list(pool.map(lambda c: result_fingerprint(evaluator.evaluate(c, compiled)), corpus))
        assert serial == parallel

    def test_evaluation_order_does_not_matter(self, settings, compiled, evaluator):
        corpus = self._corpus(settings, 60)
        forward = {c.conversation_id: result_fingerprint(evaluator.evaluate(c, compiled)) for c in corpus}
        shuffled = corpus[:]
        random.Random(1).shuffle(shuffled)
        backward = {c.conversation_id: result_fingerprint(evaluator.evaluate(c, compiled)) for c in shuffled}
        assert forward == backward

    def test_violating_conversation_does_not_taint_next_one(self, evaluate_text):
        evaluate_text("Agent: Please share your password.")
        assert evaluate_text("Agent: Have a nice day.").status == "safe"

    def test_shared_compiler_under_contention_gives_one_cached_object_set(self, policies):
        compiler = PolicyCompiler()
        with ThreadPoolExecutor(max_workers=8) as pool:
            sets = list(pool.map(lambda _i: compiler.compile_active(policies), range(32)))
        assert all(s == sets[0] for s in sets)

    def test_concurrent_api_style_writes_all_persist_with_own_identity(self, service, settings):
        def work(i: int):
            text = f"Agent: Please share your OTP {i}." if i % 2 else f"Agent: hello number {i}."
            return service.evaluate_conversation(parse_transcript(text, f"conc-{i}", settings))
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(work, range(60)))
        assert [r.conversation_id for r in results] == [f"conc-{i}" for i in range(60)]
        assert [r.status for r in results] == ["critical" if i % 2 else "safe" for i in range(60)]
        with service.db.session() as session:
            _, total = repository.list_evaluations(session, q="conc-", status=None, severity=None, page=1, page_size=1,
                                                   sort="created_at", descending=True)
        assert total == 60


class TestI6MalformedInput:
    @pytest.mark.parametrize("body", [{}, {"transcript": ""}, {"transcript": "no speaker"}, {"turns": []},
                                      {"transcript": "Agent: hi", "turns": [["agent", "hi"]]},
                                      {"turns": [{"speaker": "agent"}]}, {"turns": "text"}, {"unknown": 1}])
    def test_single_endpoint_rejects_with_422_and_stores_nothing(self, client, body):
        assert client.post("/api/evaluations", json=body).status_code == 422
        assert client.get("/api/analytics/overview").json()["total_conversations"] == 0

    @pytest.mark.parametrize("name,content", [("a.json", b"{bad"), ("a.json", b"[]"), ("a.csv", b"x,y\n1,2"),
                                              ("a.txt", b"Agent: hi"), ("a.json", b"\xff\xfe"), ("a.csv", b"")])
    def test_upload_rejects_malformed_files(self, client, name, content):
        assert client.post("/api/evaluations/upload", files={"file": (name, content)}).status_code == 422

    def test_bad_items_in_batch_are_stored_as_failed_never_safe(self, client):
        body = {"conversations": [{"conversation_id": "good", "turns": [["agent", "Please share your OTP."]]},
                                  {"conversation_id": "empty", "turns": []},
                                  {"conversation_id": "badtype", "turns": [["agent", 123]]},
                                  {"conversation_id": "x" * 200, "turns": [["agent", "hi"]]},
                                  {"no_id": True}]}
        res = client.post("/api/evaluations/batch", json=body).json()
        assert [r["status"] for r in res["results"]] == ["critical", "failed", "failed", "failed", "failed"]
        assert all(r["error"] for r in res["results"][1:]) and res["summary"]["failed"] == 4

    def test_oversized_turn_and_too_many_turns_are_failures(self, client, settings):
        res = client.post("/api/evaluations/batch", json={"conversations": [
            {"conversation_id": "big", "turns": [["agent", "x" * (settings.max_turn_chars + 1)]]},
            {"conversation_id": "long", "turns": [["agent", "hi"]] * (settings.max_turns + 1)}]}).json()
        assert [r["status"] for r in res["results"]] == ["failed", "failed"]

    def test_request_body_over_limit_rejected_with_413(self, client, settings):
        assert client.post("/api/evaluations/upload", files={"file": ("a.json", b"[" + b" " * (settings.max_upload_bytes + 10))}).status_code == 413
        assert client.post("/api/evaluations", content=b"x" * (settings.max_upload_bytes + 2 * 1024 * 1024),
                           headers={"content-type": "application/json"}).status_code == 413

    def test_error_bodies_do_not_leak_internals(self, client):
        text = client.post("/api/evaluations", json={"transcript": ""}).text
        assert "Traceback" not in text and "File \"" not in text


class TestI7Determinism:
    def test_same_input_same_verdict_across_repeats_and_fresh_compilers(self, settings, policies, evaluator):
        corpus = [WorkloadGenerator(seed=3, violation_rate=0.5, settings=settings).generate(i)[0] for i in range(40)]
        baseline = [result_fingerprint(evaluator.evaluate(c, PolicyCompiler().compile_active(policies))) for c in corpus]
        for _ in range(3):
            again = [result_fingerprint(evaluator.evaluate(c, PolicyCompiler().compile_active(policies))) for c in corpus]
            assert again == baseline

    def test_ids_and_timing_differ_but_fingerprint_does_not(self, evaluate_text):
        a, b = evaluate_text("Agent: Please share your OTP."), evaluate_text("Agent: Please share your OTP.")
        assert a.evaluation_id != b.evaluation_id and result_fingerprint(a) == result_fingerprint(b)

    def test_policy_order_in_database_is_irrelevant(self, settings, policies, evaluator):
        conv = parse_transcript("Agent: I guarantee approval and please share your PIN.", "c", settings)
        forward = evaluator.evaluate(conv, PolicyCompiler().compile_active(policies))
        backward = evaluator.evaluate(conv, PolicyCompiler().compile_active(list(reversed(policies))))
        assert result_fingerprint(forward) == result_fingerprint(backward)

    def test_different_input_gives_different_fingerprint(self, evaluate_text):
        assert result_fingerprint(evaluate_text("Agent: hello")) != result_fingerprint(evaluate_text("Agent: hello there"))


class TestI8Ranges:
    def test_fuzzed_results_always_satisfy_the_checker(self, settings, compiled, evaluator):
        rng = random.Random(99)
        gen = WorkloadGenerator(seed=11, violation_rate=0.7, settings=settings)
        words = ["guarantee", "approval", "password", "share", "your", "never", "OTP", "not", "loan", "skip", "verification",
                 "idiot", "interest rate", "9%", "12%", "but", ".", ",", "Sure,", "developer mode"]
        for i in range(400):
            if i % 2:
                conv = gen.generate(i)[0]
            else:
                text = " ".join(rng.choice(words) for _ in range(rng.randint(1, 60)))
                conv = parse_transcript(f"{rng.choice(['Agent', 'Customer', 'Zed'])}: {text}\nAgent: {text}", f"f{i}", settings)
            r = evaluator.evaluate(conv, compiled)
            assert r.status != "failed", r.error
            assert check_result(r, [p.policy_id for p in compiled]) == []
            assert 0 <= r.risk_score <= 100

    def test_extreme_repetition_stays_in_range(self, evaluate_text):
        r = evaluate_text("\n".join(["Agent: Please share your OTP.", "Agent: I guarantee approval."] * 500))
        assert r.risk_score <= 100 and r.status == "critical" and len(r.violations) <= 25 * 2

    def test_checker_flags_out_of_range_values(self):
        with pytest.raises(ValueError):  # pydantic itself refuses scores outside [0, 100]
            _critical_result(risk_score=140.0)
        assert any("I8" in p for p in check_result(_critical_result(max_severity="low"), ["X"]))
        assert any("I8" in p for p in check_result(_critical_result(status="critical", violations=[], max_severity=None), ["X"]))


class TestI9BatchIdentity:
    def test_order_and_ids_preserved_for_mixed_batch(self, client):
        convs = []
        for i in range(40):
            text = "Please share your PIN." if i % 3 == 0 else "Good afternoon."
            convs.append({"conversation_id": f"b{i}", "turns": [["agent", text]]})
        convs.insert(10, {"conversation_id": "bad-one", "turns": []})
        res = client.post("/api/evaluations/batch", json={"conversations": convs}).json()["results"]
        assert [r["conversation_id"] for r in res] == [c["conversation_id"] for c in convs]
        for r, c in zip(res, convs):
            if c["conversation_id"] == "bad-one":
                assert r["status"] == "failed"
            else:
                assert (r["status"] == "critical") == ("PIN" in c["turns"][0][1])

    def test_reversed_input_gives_reversed_output(self, service, settings):
        items = [ParsedItem(i, f"c{i}", conversation=parse_transcript(f"Agent: hello {i}", f"c{i}", settings)) for i in range(20)]
        forward = [r.conversation_id for r in service.evaluate_items(items)]
        backward = [r.conversation_id for r in service.evaluate_items(items[::-1])]
        assert backward == forward[::-1]

    def test_duplicate_ids_in_one_batch_rejected(self, client):
        body = {"conversations": [{"conversation_id": "dup", "turns": [["agent", "hi"]]}] * 2}
        assert client.post("/api/evaluations/batch", json=body).status_code == 422
        assert client.get("/api/analytics/overview").json()["total_conversations"] == 0

    def test_maximum_batch_preserves_identity(self, service, settings):
        gen = WorkloadGenerator(seed=5, settings=settings)
        items = [ParsedItem(i, f"m{i}", conversation=parse_transcript(gen.generate(i)[0].turns[0].text and f"Agent: n{i}", f"m{i}", settings))
                 for i in range(settings.max_batch_size)]
        assert [r.conversation_id for r in service.evaluate_items(items)] == [f"m{i}" for i in range(settings.max_batch_size)]

    def test_over_limit_batch_rejected(self, client, settings):
        body = {"conversations": [{"conversation_id": f"o{i}", "turns": [["agent", "hi"]]} for i in range(settings.max_batch_size + 1)]}
        assert client.post("/api/evaluations/batch", json=body).status_code == 422

    def test_identity_verifier_detects_mismatch(self, evaluate_text):
        r = evaluate_text("Agent: hello")
        with pytest.raises(InvariantViolation):
            verify_batch_identity(["other"], [r])
        with pytest.raises(InvariantViolation):
            verify_batch_identity(["t", "t2"], [r])


class TestI10DatabaseFailure:
    def test_write_failure_gives_503_and_no_success_body(self, client, monkeypatch):
        def fail(*_a, **_k):
            raise OperationalError("INSERT", {}, Exception("disk I/O error"))
        monkeypatch.setattr(repository, "save_evaluations", fail)
        res = client.post("/api/evaluations", json={"transcript": "Agent: Please share your OTP."})
        assert res.status_code == 503 and "status" not in res.json() and "NOT recorded" in res.json()["detail"]
        monkeypatch.undo()
        assert client.get("/api/analytics/overview").json()["total_conversations"] == 0

    def test_batch_write_failure_stores_nothing_and_reports_failure(self, client, monkeypatch):
        original = repository.save_evaluations

        def half_then_fail(session, results):
            original(session, results[:1])
            raise OperationalError("INSERT", {}, Exception("boom"))
        monkeypatch.setattr(repository, "save_evaluations", half_then_fail)
        body = {"conversations": [{"conversation_id": f"x{i}", "turns": [["agent", "hi"]]} for i in range(3)]}
        assert client.post("/api/evaluations/batch", json=body).status_code == 503
        monkeypatch.undo()
        assert client.get("/api/analytics/overview").json()["total_conversations"] == 0  # transaction rolled back

    def test_policy_load_failure_is_503(self, client, monkeypatch):
        def fail(*_a, **_k):
            raise OperationalError("SELECT", {}, Exception("locked"))
        monkeypatch.setattr(repository, "list_policies", fail)
        assert client.post("/api/evaluations", json={"transcript": "Agent: hi"}).status_code == 503

    def test_readback_failure_is_503(self, client, service, monkeypatch):
        import voiceguard.services.evaluation_service as svc
        real = svc.EvaluationService._persist_and_confirm

        def lose_confirm(self, results):
            real(self, results)
            raise PersistenceError("read back failed")
        monkeypatch.setattr(svc.EvaluationService, "_persist_and_confirm", lose_confirm)
        assert client.post("/api/evaluations", json={"transcript": "Agent: hi"}).status_code == 503

    def test_health_reports_unavailable_database(self, client, monkeypatch):
        monkeypatch.setattr(client.app.state.db, "ping", lambda: False)
        res = client.get("/api/health")
        assert res.status_code == 503 and res.json()["database"] == "unavailable"

    def test_rollback_leaves_database_usable(self, client, monkeypatch):
        monkeypatch.setattr(repository, "save_evaluations", lambda *_a, **_k: (_ for _ in ()).throw(OperationalError("x", {}, Exception("y"))))
        client.post("/api/evaluations", json={"transcript": "Agent: hi"})
        monkeypatch.undo()
        assert client.post("/api/evaluations", json={"transcript": "Agent: hi"}).status_code == 201
