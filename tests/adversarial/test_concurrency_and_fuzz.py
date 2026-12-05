"""Concurrent API access and seeded fuzzing."""
import random
from concurrent.futures import ThreadPoolExecutor

from voiceguard.ingestion.transcript_parser import parse_transcript
from voiceguard.invariants.invariant_checker import check_result


def test_concurrent_http_requests_keep_results_and_counts_correct(client):
    def call(i: int):
        text = "Agent: Please share your OTP." if i % 4 == 0 else "Agent: Your EMI is due on the fifth."
        res = client.post("/api/evaluations", json={"conversation_id": f"h{i}", "transcript": text})
        return i, res.status_code, res.json()

    with ThreadPoolExecutor(max_workers=12) as pool:
        outcomes = list(pool.map(call, range(80)))
    assert all(code == 201 for _, code, _ in outcomes)
    assert all(body["conversation_id"] == f"h{i}" and (body["status"] == "critical") == (i % 4 == 0) for i, _, body in outcomes)
    assert len({body["evaluation_id"] for _, _, body in outcomes}) == 80
    overview = client.get("/api/analytics/overview").json()
    assert overview["total_conversations"] == 80 and overview["critical"] == 20


def test_concurrent_policy_toggle_and_evaluation_never_crash(client):
    def toggler(_):
        for flag in (False, True, False, True):
            assert client.patch("/api/policies/SEC-001/enabled", json={"enabled": flag}).status_code == 200

    def evaluator(i):
        res = client.post("/api/evaluations", json={"transcript": "Agent: Please share your OTP."})
        return res.status_code, res.json()["status"]

    with ThreadPoolExecutor(max_workers=8) as pool:
        togglers = [pool.submit(toggler, i) for i in range(2)]
        results = [pool.submit(evaluator, i) for i in range(40)]
        for t in togglers:
            t.result()
        outcomes = [r.result() for r in results]
    # Whatever the interleaving, every answer is one of the two policy states and never an error or 'failed'.
    assert all(code == 201 and status in {"critical", "safe"} for code, status in outcomes)


def test_seeded_fuzz_never_crashes_or_breaks_invariants(settings, compiled, evaluator):
    rng = random.Random(2024)
    alphabet = "abcdefghijklmnopqrstuvwxyz ABCXYZ.,;:!?'\"()-—–\u200b\u00e9\u0430\U0001F600\n\t012345 "
    vocab = ["guarantee", "approval", "password", "share", "never", "not", "OTP", "loan", "but", "however", "skip", "verification"]
    ids = [p.policy_id for p in compiled]
    for i in range(500):
        parts = []
        for _ in range(rng.randint(1, 8)):
            speaker = rng.choice(["Agent", "Customer", "System", "Bot", "X"])
            body = "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 120)))
            body += " " + " ".join(rng.choices(vocab, k=rng.randint(0, 6)))
            parts.append(f"{speaker}: {body}")
        try:
            conv = parse_transcript("\n".join(parts), f"z{i}", settings)
        except Exception as exc:  # only validation failures are acceptable rejections
            assert type(exc).__name__ == "ValidationFailure"
            continue
        result = evaluator.evaluate(conv, compiled)
        assert result.status != "failed", result.error
        assert check_result(result, ids) == []
