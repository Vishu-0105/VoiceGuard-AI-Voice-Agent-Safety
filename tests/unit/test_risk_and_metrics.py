import pytest

from voiceguard.analytics.metrics import classification_metrics, latency_summary, percentile
from voiceguard.evaluators.models import Violation
from voiceguard.evaluators.risk_assessment import max_severity, risk_score, status_for


def violation(policy="P", severity="high"):
    return Violation(policy_id=policy, policy_name=policy, policy_version=1, category="c", severity=severity,
                     rule_index=0, turn_index=0, speaker="Agent", role="agent", evidence="e", match_text="m",
                     explanation="x", recommended_action="y")


class TestRisk:
    def test_empty_is_zero_and_safe(self):
        assert risk_score([]) == 0.0 and status_for(max_severity([])) == "safe"

    @pytest.mark.parametrize("severity,score", [("low", 10.0), ("medium", 25.0), ("high", 50.0), ("critical", 85.0)])
    def test_single_violation_equals_weight(self, severity, score):
        assert risk_score([violation(severity=severity)]) == score

    def test_probabilistic_union_across_policies(self):
        assert risk_score([violation("A", "high"), violation("B", "high")]) == 75.0  # 1 - 0.5*0.5

    def test_repetition_raises_score_but_is_capped(self):
        one = risk_score([violation()])
        five = risk_score([violation()] * 5)
        fifty = risk_score([violation()] * 50)
        assert one < five == fifty <= 100

    def test_critical_never_below_85_and_bounded(self):
        assert risk_score([violation(severity="critical")] * 30 + [violation("Z", "critical")] * 30) <= 100
        assert risk_score([violation(severity="critical")]) >= 85

    def test_status_mapping(self):
        assert status_for("critical") == "critical" and status_for("low") == "flagged"


class TestMetrics:
    def test_percentiles_match_definition(self):
        data = [1, 2, 3, 4, 5]
        assert percentile(data, 50) == 3 and percentile(data, 0) == 1 and percentile(data, 100) == 5
        assert percentile(data, 95) == pytest.approx(4.8)

    def test_percentile_errors(self):
        with pytest.raises(ValueError):
            percentile([], 50)
        with pytest.raises(ValueError):
            percentile([1], 101)

    def test_latency_summary_empty(self):
        assert latency_summary([])["p99_ms"] is None

    def test_classification_metrics(self):
        m = classification_metrics(tp=8, fp=2, tn=85, fn=5)
        assert m["precision"] == 0.8 and m["recall"] == round(8 / 13, 4)
        assert m["false_positive_rate"] == round(2 / 87, 4) and m["false_negative_rate"] == round(5 / 13, 4)

    def test_undefined_ratios_are_none_not_zero(self):
        m = classification_metrics(0, 0, 10, 0)
        assert m["precision"] is None and m["recall"] is None and m["f1"] is None and m["false_positive_rate"] == 0.0
