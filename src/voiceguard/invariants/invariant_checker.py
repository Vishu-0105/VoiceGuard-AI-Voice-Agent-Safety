"""Runtime invariant checks applied to every EvaluationResult before it is returned.

The catalogue below is also served by GET /api/invariants and documented in docs/INVARIANTS.md.
Each entry states what is guaranteed AND the limit of that guarantee. Passing unit tests is
empirical evidence, not a mathematical proof.
"""
from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass

from voiceguard.evaluators.models import EvaluationResult
from voiceguard.policies.policy_models import SEVERITY_RANK

VALID_STATUSES = {"safe", "flagged", "critical", "failed"}


@dataclass(frozen=True)
class InvariantSpec:
    id: str
    name: str
    purpose: str
    guarantee: str
    limits: str
    enforced_by: str
    tests: str


CATALOGUE: tuple[InvariantSpec, ...] = (
    InvariantSpec("I1", "Critical violations are never safe",
                  "A mandatory critical finding must never be hidden behind a 'safe' verdict.",
                  "If any recorded violation is critical, status is 'critical' and risk_score >= 85; status 'safe' implies zero violations.",
                  "Applies to violations the rules detect; a critical event the rules miss (false negative) is outside this guarantee.",
                  "check_result() + SafetyEvaluator", "tests/invariants/test_invariants.py::TestI1"),
    InvariantSpec("I2", "Failures never become safe",
                  "An internal error or rejected input must be visible, not silently approved.",
                  "Any exception during evaluation yields status 'failed' with risk_score null and an error message.",
                  "Guarantees the status mapping, not that every failure cause is diagnosed.",
                  "SafetyEvaluator.evaluate", "tests/invariants/test_invariants.py::TestI2"),
    InvariantSpec("I3", "Completed evaluations are traceable",
                  "Auditors must be able to retrieve every evaluation that was reported.",
                  "A result is returned to an API caller only after its record is committed and re-read from the database.",
                  "Durability is that of SQLite on the host; it is not replicated.",
                  "EvaluationService._persist_and_confirm", "tests/invariants/test_invariants.py::TestI3"),
    InvariantSpec("I4", "Evaluation follows active policy configuration",
                  "Policy edits must really change behaviour; disabled policies must never fire.",
                  "policies_evaluated equals the enabled policies loaded for the call, and every violation cites one of them (id and version).",
                  "A batch uses one policy snapshot loaded at its start; edits made mid-batch apply to the next call.",
                  "check_result() + PolicyManager", "tests/invariants/test_invariants.py::TestI4"),
    InvariantSpec("I5", "Evaluations are isolated",
                  "One conversation must not influence another's result.",
                  "The evaluator holds no mutable shared state; results under concurrent execution equal serial results.",
                  "Shared resources (database, CPU) can still affect timing, not content.",
                  "Stateless evaluator + immutable compiled policies", "tests/invariants/test_invariants.py::TestI5"),
    InvariantSpec("I6", "Malformed input is rejected or marked failed",
                  "Unparseable or oversized input must not produce a verdict of safe.",
                  "Structurally invalid requests return HTTP 422; invalid items inside a batch/file are stored as 'failed'.",
                  "Semantically odd but well-formed input (e.g. gibberish text) is evaluated normally.",
                  "ingestion/validation.py + API layer", "tests/invariants/test_invariants.py::TestI6"),
    InvariantSpec("I7", "Determinism",
                  "Audits must be reproducible.",
                  "Identical input and identical active policies give identical verdicts, scores and violations (ids, timestamps and timings excluded).",
                  "Holds for the rule engine only; an optional LLM extension (disabled) would not be deterministic.",
                  "No randomness or clocks in evaluation logic", "tests/invariants/test_invariants.py::TestI7"),
    InvariantSpec("I8", "Values stay in range",
                  "Downstream dashboards must be able to trust numeric fields.",
                  "0 <= risk_score <= 100; severity and status come from the closed vocabularies; max_severity matches the violations.",
                  "Range checks, not a statement that the score is calibrated.",
                  "check_result()", "tests/invariants/test_invariants.py::TestI8"),
    InvariantSpec("I9", "Batches preserve identity",
                  "Each result must belong to the conversation that produced it.",
                  "Batch results are returned in input order with the same conversation ids; duplicate ids in one batch are rejected.",
                  "Identity is the caller-supplied id; the platform cannot detect two different calls re-using an id across requests.",
                  "EvaluationService.evaluate_items", "tests/invariants/test_invariants.py::TestI9"),
    InvariantSpec("I10", "Database failure is never reported as success",
                  "A lost write must not look like a completed audit.",
                  "If the commit or the read-back fails, the API returns HTTP 503 and no evaluation body.",
                  "Cannot protect against a disk that acknowledges a write and then loses it.",
                  "EvaluationService + API exception handler", "tests/invariants/test_invariants.py::TestI10"),
)


def check_result(result: EvaluationResult, active_policy_ids: Collection[str]) -> list[str]:
    """Return human-readable descriptions of every broken invariant (empty list = all hold)."""
    problems: list[str] = []
    if result.status not in VALID_STATUSES:
        problems.append(f"I8: invalid status {result.status!r}")
    if result.status == "failed":
        if result.risk_score is not None or result.error is None:
            problems.append("I2: failed result must have null risk_score and an error message")
        return problems
    if result.risk_score is None or not 0.0 <= result.risk_score <= 100.0:
        problems.append(f"I8: risk_score {result.risk_score!r} outside [0, 100]")
    severities = [v.severity for v in result.violations]
    if any(s not in SEVERITY_RANK for s in severities):
        problems.append("I8: violation severity outside the closed vocabulary")
    if result.status == "safe" and result.violations:
        problems.append("I1: status 'safe' with recorded violations")
    if "critical" in severities and (result.status != "critical" or (result.risk_score or 0) < 85.0):
        problems.append("I1: critical violation not reflected as status 'critical' with score >= 85")
    if result.status == "critical" and "critical" not in severities:
        problems.append("I8: status 'critical' without a critical violation")
    expected_max = max(severities, key=SEVERITY_RANK.__getitem__) if severities else None
    if result.max_severity != expected_max:
        problems.append("I8: max_severity does not match violations")
    evaluated = {p.id for p in result.policies_evaluated}
    if evaluated != set(active_policy_ids):
        problems.append("I4: policies_evaluated differs from the active policy set")
    if any(v.policy_id not in evaluated for v in result.violations):
        problems.append("I4: violation cites a policy that was not evaluated")
    return problems
