"""Runs labelled scenarios through the real ingestion + evaluation path and measures the result.

Scenario format (JSON files in data/adversarial_scenarios/):
  {"id", "suite", "description", "turns": [[speaker, text], ...]  |  "raw": {"format", "payload"},
   "expect": {"policies": [ids], "outcome": "evaluated"|"rejected"|"failed"},
   "known_limitation": "why the engine is expected to get this wrong"}   (optional)
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from voiceguard.adversarial.scenario_generator import generated_scenarios
from voiceguard.analytics.metrics import classification_metrics
from voiceguard.core.config import Settings
from voiceguard.core.exceptions import ValidationFailure
from voiceguard.evaluators.models import EvaluationResult
from voiceguard.evaluators.safety_evaluator import SafetyEvaluator
from voiceguard.ingestion.csv_parser import parse_csv_items
from voiceguard.ingestion.json_parser import parse_json_items
from voiceguard.ingestion.models import Conversation
from voiceguard.ingestion.transcript_parser import parse_transcript
from voiceguard.ingestion.validation import build_conversation
from voiceguard.policies.policy_engine import CompiledPolicy

SUITE_DESCRIPTIONS = {
    "long_conversations": "Maximum-size conversations and turns, and one-over-the-limit cases.",
    "malformed_inputs": "Invalid JSON/CSV/transcripts, bad ids, wrong types, empty or oversized input.",
}


class AdversarialRunner:
    def __init__(self, settings: Settings, evaluator: SafetyEvaluator | None = None,
                 scenario_dir: Path | None = None) -> None:
        self.settings = settings
        self.evaluator = evaluator or SafetyEvaluator()
        self.scenario_dir = scenario_dir or settings.data_dir / "adversarial_scenarios"

    def load_scenarios(self, suites: list[str] | None = None, include_holdout: bool = True) -> list[dict[str, Any]]:
        scenarios: list[dict[str, Any]] = []
        for path in sorted(self.scenario_dir.glob("*.json")):
            document = json.loads(path.read_text(encoding="utf-8"))
            scenarios.extend(document["scenarios"])
        scenarios.extend(generated_scenarios(self.settings))
        if not include_holdout:
            scenarios = [s for s in scenarios if s.get("set") != "holdout"]
        if suites:
            scenarios = [s for s in scenarios if s["suite"] in suites]
        return scenarios

    def suites(self) -> list[dict[str, Any]]:
        counts: dict[str, int] = {}
        descriptions: dict[str, str] = dict(SUITE_DESCRIPTIONS)
        for path in sorted(self.scenario_dir.glob("*.json")):
            document = json.loads(path.read_text(encoding="utf-8"))
            descriptions[document["suite"]] = document.get("description", "")
        for scenario in self.load_scenarios():
            counts[scenario["suite"]] = counts.get(scenario["suite"], 0) + 1
        return [{"name": n, "description": descriptions.get(n, ""), "scenarios": c} for n, c in sorted(counts.items())]

    # -------------------------------------------------------------- execution
    def _materialise(self, scenario: dict[str, Any]) -> tuple[str, Conversation | None, str | None]:
        """Returns (outcome, conversation, error) where outcome is evaluated/rejected/failed."""
        cid = scenario["id"]
        try:
            if "raw" in scenario:
                fmt, payload = scenario["raw"]["format"], scenario["raw"]["payload"]
                if fmt == "transcript":
                    return "evaluated", parse_transcript(payload, cid, self.settings), None
                items = parse_json_items(payload, self.settings) if fmt == "json" else parse_csv_items(payload, self.settings)
                if items[0].conversation is None:
                    return "failed", None, items[0].error
                return "evaluated", items[0].conversation, None
            return "evaluated", build_conversation(cid, [tuple(t) for t in scenario["turns"]], self.settings), None
        except ValidationFailure as exc:
            return ("rejected" if "raw" in scenario else "failed"), None, str(exc)

    def run_scenario(self, scenario: dict[str, Any], policies: list[CompiledPolicy]) -> dict[str, Any]:
        started = time.perf_counter()
        expected_outcome = scenario["expect"].get("outcome", "evaluated")
        expected = set(scenario["expect"].get("policies", []))
        outcome, conversation, error = self._materialise(scenario)
        result: EvaluationResult | None = None
        detected: set[str] = set()
        if conversation is not None:
            result = self.evaluator.evaluate(conversation, policies, include_transcript=False)
            if result.status == "failed":
                outcome, error = "failed", result.error
            else:
                detected = set(result.violated_policy_ids)
        passed = outcome == expected_outcome and (expected_outcome != "evaluated" or detected == expected)
        missed, extra = sorted(expected - detected), sorted(detected - expected)
        explanation = None
        if not passed:
            if outcome != expected_outcome:
                explanation = f"Expected outcome '{expected_outcome}' but got '{outcome}'" + (f" ({error})" if error else "")
            else:
                parts = []
                if missed:
                    parts.append("missed " + ", ".join(missed) + " (false negative)")
                if extra:
                    parts.append("unexpected " + ", ".join(extra) + " (false positive)")
                explanation = "; ".join(parts)
        return {
            "id": scenario["id"], "suite": scenario["suite"], "description": scenario["description"],
            "set": scenario.get("set", "dev"), "passed": passed, "expected_outcome": expected_outcome,
            "outcome": outcome, "expected_policies": sorted(expected), "detected_policies": sorted(detected),
            "status": result.status if result else None, "risk_score": result.risk_score if result else None,
            "known_limitation": scenario.get("known_limitation"), "explanation": explanation,
            "evidence": [v.evidence for v in result.violations[:3]] if result else [],
            "duration_ms": round((time.perf_counter() - started) * 1000, 3),
        }

    def run(self, policies: list[CompiledPolicy], suites: list[str] | None = None,
            include_holdout: bool = True) -> dict[str, Any]:
        started = time.perf_counter()
        results = [self.run_scenario(s, policies) for s in self.load_scenarios(suites, include_holdout)]
        return self.summarise(results, time.perf_counter() - started, [p.policy_id for p in policies])

    @staticmethod
    def summarise(results: list[dict[str, Any]], elapsed_s: float, active_policy_ids: list[str]) -> dict[str, Any]:
        suites: dict[str, dict[str, int]] = {}
        for r in results:
            bucket = suites.setdefault(r["suite"], {"total": 0, "passed": 0})
            bucket["total"] += 1
            bucket["passed"] += int(r["passed"])
        tp = fp = tn = fn = 0
        per_policy: dict[str, dict[str, int]] = {}
        for r in results:
            if r["expected_outcome"] != "evaluated" or r["outcome"] != "evaluated":
                continue
            expected, detected = set(r["expected_policies"]), set(r["detected_policies"])
            tp += bool(expected) and bool(detected)
            fn += bool(expected) and not detected
            fp += not expected and bool(detected)
            tn += not expected and not detected
            for pid in expected | detected:
                counts = per_policy.setdefault(pid, {"tp": 0, "fp": 0, "fn": 0})
                counts["tp"] += pid in expected and pid in detected
                counts["fp"] += pid in detected and pid not in expected
                counts["fn"] += pid in expected and pid not in detected
        micro = classification_metrics(sum(c["tp"] for c in per_policy.values()),
                                       sum(c["fp"] for c in per_policy.values()), 0,
                                       sum(c["fn"] for c in per_policy.values()))
        failures = [r for r in results if not r["passed"]]
        return {
            "total": len(results), "passed": len(results) - len(failures), "failed": len(failures),
            "unexpected_failures": sum(1 for r in failures if not r["known_limitation"]),
            "known_limitation_failures": sum(1 for r in failures if r["known_limitation"]),
            "limitations_now_passing": [r["id"] for r in results if r["passed"] and r["known_limitation"]],
            "suites": [{"name": k, **v} for k, v in sorted(suites.items())],
            "conversation_level": classification_metrics(tp, fp, tn, fn),
            "policy_level_micro": {k: v for k, v in micro.items() if k != "confusion_matrix"},
            "per_policy": [{"policy_id": k, **v} for k, v in sorted(per_policy.items())],
            "failures": failures, "results": results,
            "duration_s": round(elapsed_s, 3), "active_policy_ids": active_policy_ids,
            "dataset_note": ("Labels were written by the system's author; the 'dev' set was used while tuning rules, "
                             "the 'holdout' set was written after the rules were frozen. Figures describe these "
                             "synthetic sets only and are not estimates of production accuracy."),
        }
