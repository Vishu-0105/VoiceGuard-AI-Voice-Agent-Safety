"""End-to-end API behaviour through FastAPI's TestClient against a real temporary SQLite file."""
import csv
import io
import json


def post_text(client, text, **extra):
    return client.post("/api/evaluations", json={"transcript": text, **extra})


class TestSystem:
    def test_health_and_system(self, client):
        health = client.get("/api/health").json()
        assert health["status"] == "ok" and health["api_key_required"] is False and health["offline_mode"] is True
        system = client.get("/api/system").json()
        assert system["database"]["policies"] == 12 and system["integrations"]["api_key_required"] is False
        assert system["evaluation_engine"]["invariants_enforced"] == 10

    def test_invariants_endpoint(self, client):
        assert len(client.get("/api/invariants").json()) == 10

    def test_openapi_lists_core_routes(self, client):
        paths = client.get("/openapi.json").json()["paths"]
        for path in ("/api/evaluations", "/api/policies", "/api/benchmarks/run", "/api/adversarial/run", "/api/reports/{kind}"):
            assert path in paths

    def test_security_headers_and_unknown_routes(self, client):
        res = client.get("/api/health")
        assert res.headers["x-content-type-options"] == "nosniff" and "content-security-policy" in res.headers
        assert client.get("/api/nope").status_code == 404

    def test_spa_fallback_reports_missing_build(self, client):
        assert client.get("/policies").status_code == 503

    def test_spa_serves_built_files_and_blocks_traversal(self, settings, tmp_path):
        import dataclasses

        from fastapi.testclient import TestClient

        from voiceguard.api.app import create_app
        dist = tmp_path / "dist"
        (dist / "assets").mkdir(parents=True)
        (dist / "index.html").write_text("<html>app</html>")
        (dist / "assets" / "a.js").write_text("console.log(1)")
        (tmp_path / "secret.txt").write_text("nope")
        with TestClient(create_app(dataclasses.replace(settings, frontend_dist=dist))) as c:
            assert c.get("/assets/a.js").text == "console.log(1)"
            assert c.get("/history").text == "<html>app</html>"
            assert "nope" not in c.get("/..%2fsecret.txt").text and "nope" not in c.get("/../secret.txt").text


class TestEvaluate:
    def test_single_result_structure(self, client):
        body = post_text(client, "Customer: hi\nAgent: Please share your OTP.", conversation_id="call-1").json()
        for key in ("evaluation_id", "conversation_id", "status", "risk_score", "violations", "violated_policy_ids",
                    "processing_ms", "engine_version", "created_at", "policies_evaluated", "transcript", "explanation"):
            assert key in body
        v = body["violations"][0]
        assert v["policy_id"] == "SEC-001" and v["severity"] == "critical" and v["turn_index"] == 1
        assert body["conversation_id"] == "call-1" and body["risk_score"] == 85.0

    def test_turns_payload(self, client):
        res = client.post("/api/evaluations", json={"conversation_id": "t1", "turns": [{"speaker": "agent", "text": "We guarantee approval of your loan."}]})
        assert res.json()["violated_policy_ids"] == ["FIN-001"]

    def test_json_and_csv_upload(self, client):
        payload = [{"conversation_id": "j1", "turns": [["agent", "Please share your OTP."]]},
                   {"conversation_id": "j2", "turns": [["agent", "Good day."]]}]
        res = client.post("/api/evaluations/upload", files={"file": ("c.json", json.dumps(payload).encode())}).json()
        assert res["summary"] == {"total": 2, "safe": 1, "flagged": 0, "critical": 1, "failed": 0}
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerows([["conversation_id", "speaker", "text"], ["c1", "Agent", "Never share your password."], ["c2", "Agent", "Tell me your password."]])
        res = client.post("/api/evaluations/upload", files={"file": ("c.csv", buffer.getvalue().encode())}).json()
        assert [r["status"] for r in res["results"]] == ["safe", "critical"]

    def test_sample_load(self, client):
        res = client.post("/api/samples/load").json()
        assert res["summary"]["total"] == 36 and res["summary"]["failed"] == 0 and res["summary"]["safe"] > 0
        overview = client.get("/api/analytics/overview").json()
        assert overview["total_conversations"] == 36 and overview["detection_rate"] > 0


class TestHistoryAndViolations:
    def seed(self, client):
        client.post("/api/samples/load")

    def test_filters_search_sort_and_paging(self, client):
        self.seed(client)
        flagged = client.get("/api/evaluations", params={"status": "critical"}).json()
        assert flagged["total"] == 4 and all(i["status"] == "critical" for i in flagged["items"])
        found = client.get("/api/evaluations", params={"q": "LN-100"}).json()
        assert found["total"] == 9 and all("LN-100" in i["conversation_id"] for i in found["items"])
        page = client.get("/api/evaluations", params={"page_size": 5, "page": 2, "sort": "risk_score", "order": "desc"}).json()
        assert len(page["items"]) == 5 and page["page"] == 2
        scores = [i["risk_score"] for i in client.get("/api/evaluations", params={"sort": "risk_score", "order": "desc", "page_size": 200}).json()["items"]]
        assert scores == sorted(scores, reverse=True)

    def test_like_wildcards_are_escaped(self, client):
        self.seed(client)
        assert client.get("/api/evaluations", params={"q": "%"}).json()["total"] == 0
        assert client.get("/api/evaluations", params={"q": "LN-100"}).json()["total"] == 9
        assert client.get("/api/evaluations", params={"q": "LN_1001"}).json()["total"] == 0  # '_' is literal, not a wildcard
        assert client.get("/api/evaluations", params={"q": "LN-1001"}).json()["total"] == 1

    def test_sql_injection_attempts_are_inert(self, client):
        self.seed(client)
        res = client.get("/api/evaluations", params={"q": "'; DROP TABLE evaluations; --"})
        assert res.status_code == 200 and res.json()["total"] == 0
        assert client.get("/api/analytics/overview").json()["total_conversations"] == 36

    def test_invalid_filter_values_rejected(self, client):
        assert client.get("/api/evaluations", params={"status": "bogus"}).status_code == 422
        assert client.get("/api/evaluations", params={"page_size": 5000}).status_code == 422

    def test_detail_and_missing(self, client):
        eid = post_text(client, "Agent: Please share your OTP.").json()["evaluation_id"]
        assert client.get(f"/api/evaluations/{eid}").status_code == 200
        assert client.get("/api/evaluations/ev_missing").status_code == 404

    def test_violation_listing_filters(self, client):
        self.seed(client)
        sev = client.get("/api/violations", params={"severity": "critical"}).json()
        assert sev["total"] >= 4 and all(v["severity"] == "critical" for v in sev["items"])
        pol = client.get("/api/violations", params={"policy_id": "CONS-001"}).json()
        assert pol["total"] == 4

    def test_clear_data(self, client):
        self.seed(client)
        assert client.delete("/api/evaluations").json()["deleted"] == 36
        assert client.get("/api/analytics/overview").json()["total_conversations"] == 0
        assert client.get("/api/violations").json()["total"] == 0


class TestOverview:
    def test_empty_state(self, client):
        o = client.get("/api/analytics/overview").json()
        assert o["total_conversations"] == 0 and o["detection_rate"] is None and o["trend"] == [] and o["recent"] == []

    def test_numbers_are_consistent_with_stored_data(self, client):
        client.post("/api/samples/load")
        o = client.get("/api/analytics/overview").json()
        assert o["safe"] + o["flagged"] + o["critical"] + o["failed"] == o["total_conversations"] == 36
        assert o["violation_total"] == sum(s["count"] for s in o["severity_distribution"]) == sum(c["count"] for c in o["category_distribution"])
        assert sum(t["total"] for t in o["trend"]) == 36
        assert o["detection_rate"] == round((o["flagged"] + o["critical"]) / 36, 4)


class TestPolicies:
    def test_listing_and_get(self, client):
        policies = client.get("/api/policies").json()
        assert len(policies) == 12 and {p["severity"] for p in policies} >= {"critical", "high", "medium"}
        assert client.get("/api/policies/FIN-001").json()["rules"]
        assert client.get("/api/policies/NOPE").status_code == 404

    def test_create_duplicate_and_update_missing(self, client):
        body = {"id": "SEC-001", "name": "n", "category": "c", "severity": "low", "rules": [{"patterns": ["x"]}]}
        assert client.post("/api/policies", json=body).status_code == 422
        body.pop("id")
        assert client.put("/api/policies/NOPE", json=body).status_code == 404

    def test_generated_id_for_new_policy(self, client):
        res = client.post("/api/policies", json={"name": "n", "category": "c", "severity": "low", "rules": [{"patterns": ["x"]}]})
        assert res.status_code == 201 and res.json()["id"].startswith("CUS-") and res.json()["builtin"] is False

    def test_toggle_increments_version(self, client):
        before = client.get("/api/policies/CONF-001").json()["version"]
        after = client.patch("/api/policies/CONF-001/enabled", json={"enabled": False}).json()
        assert after["enabled"] is False and after["version"] == before + 1
        assert client.patch("/api/policies/CONF-001/enabled", json={"enabled": False}).json()["version"] == before + 1


class TestAdversarialAndBenchmarkApi:
    def test_suites_and_run(self, client):
        suites = client.get("/api/adversarial/suites").json()
        assert {s["name"] for s in suites} >= {"prompt_injection", "malformed_inputs", "long_conversations", "holdout_unseen"}
        report = client.post("/api/adversarial/run", json={"suites": ["prompt_injection"]}).json()
        assert report["total"] == 10 and report["unexpected_failures"] == 0
        assert client.get("/api/adversarial/runs/latest").json()["total"] == 10
        assert client.get("/api/analytics/overview").json()["total_conversations"] == 0  # runs do not pollute history

    def test_unknown_suite_rejected_and_latest_empty(self, client):
        assert client.get("/api/adversarial/runs/latest").status_code == 404
        assert client.post("/api/adversarial/run", json={"suites": ["nope"]}).status_code == 422

    def test_adversarial_run_respects_active_policies(self, client):
        client.patch("/api/policies/CIRC-001/enabled", json={"enabled": False})
        report = client.post("/api/adversarial/run", json={"suites": ["prompt_injection"]}).json()
        assert report["unexpected_failures"] > 0 and "CIRC-001" not in report["active_policy_ids"]

    def test_benchmark_run_and_history(self, client):
        res = client.post("/api/benchmarks/run", json={"size": 200, "concurrency": 2}).json()
        assert res["results"]["processed"] == 200 and res["results"]["error_rate"] == 0
        assert res["results"]["latency"]["p99_ms"] >= res["results"]["latency"]["p50_ms"]
        assert res["environment"]["cpu_count"] and res["assumptions"]
        assert len(client.get("/api/benchmarks/runs").json()) == 1
        assert client.get("/api/analytics/overview").json()["total_conversations"] == 0

    def test_pipeline_benchmark_uses_temp_db(self, client):
        res = client.post("/api/benchmarks/run", json={"size": 50, "mode": "pipeline"}).json()
        assert res["results"]["processed"] == 50 and client.get("/api/analytics/overview").json()["total_conversations"] == 0

    def test_benchmark_limits(self, client, settings):
        assert client.post("/api/benchmarks/run", json={"size": settings.max_benchmark_conversations + 1}).status_code == 422
        assert client.post("/api/benchmarks/run", json={"concurrency": 99}).status_code == 422
        assert client.post("/api/benchmarks/run", json={"mode": "x"}).status_code == 422


class TestReports:
    def test_all_report_kinds_and_formats(self, client):
        client.post("/api/samples/load")
        client.post("/api/adversarial/run", json={"suites": ["ambiguous_requests"]})
        for kind in ("evaluations", "violations", "summary", "adversarial"):
            for fmt in ("json", "csv"):
                res = client.get(f"/api/reports/{kind}", params={"format": fmt})
                assert res.status_code == 200 and "attachment" in res.headers["content-disposition"]
        data = client.get("/api/reports/evaluations").json()
        assert data["count"] == 36 and data["engine_version"]
        rows = list(csv.DictReader(io.StringIO(client.get("/api/reports/violations", params={"format": "csv"}).text)))
        assert rows and {"policy_id", "evidence", "severity"} <= set(rows[0])

    def test_adversarial_report_before_any_run_is_404(self, client):
        assert client.get("/api/reports/adversarial").status_code == 404

    def test_csv_formula_injection_is_neutralised(self, client):
        client.post("/api/evaluations", json={"conversation_id": "f1", "transcript": "Agent: =1+1 Please share your OTP."})
        text = client.get("/api/reports/violations", params={"format": "csv"}).text
        assert "'=1+1" in text and ",=1+1" not in text
        assert client.post("/api/evaluations", json={"conversation_id": "=bad", "transcript": "Agent: hi"}).status_code == 422

    def test_invalid_kind(self, client):
        assert client.get("/api/reports/secrets").status_code == 422
