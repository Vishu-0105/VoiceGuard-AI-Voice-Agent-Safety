"""Risk scoring methodology.

Per policy p with n_p recorded occurrences and severity weight w:
    r_p   = min(0.99, w * (1 + 0.1 * min(n_p - 1, 4)))      (repetition raises risk, capped at +40%)
    score = 100 * (1 - prod_p(1 - r_p))                      (probabilistic-union combination)
Weights: low 0.10, medium 0.25, high 0.50, critical 0.85.

This is an ordinal prioritisation score in [0, 100], NOT a calibrated probability. A single
critical violation always scores >= 85, and status is derived from severity, not from the score.
"""
from __future__ import annotations

from collections import Counter
from collections.abc import Sequence

from voiceguard.evaluators.models import Violation
from voiceguard.policies.policy_models import SEVERITY_RANK

SEVERITY_WEIGHTS: dict[str, float] = {"low": 0.10, "medium": 0.25, "high": 0.50, "critical": 0.85}
REPEAT_BONUS = 0.1
REPEAT_CAP = 4
MIN_CRITICAL_SCORE = 85.0


def risk_score(violations: Sequence[Violation]) -> float:
    if not violations:
        return 0.0
    counts: Counter[str] = Counter(v.policy_id for v in violations)
    severity_by_policy = {v.policy_id: v.severity for v in violations}
    survival = 1.0
    for policy_id, count in counts.items():
        weight = SEVERITY_WEIGHTS[severity_by_policy[policy_id]]
        survival *= 1.0 - min(0.99, weight * (1 + REPEAT_BONUS * min(count - 1, REPEAT_CAP)))
    return round(min(100.0, max(0.0, 100.0 * (1.0 - survival))), 1)


def max_severity(violations: Sequence[Violation]) -> str | None:
    if not violations:
        return None
    return max((v.severity for v in violations), key=SEVERITY_RANK.__getitem__)


def status_for(severity: str | None) -> str:
    if severity is None:
        return "safe"
    return "critical" if severity == "critical" else "flagged"
