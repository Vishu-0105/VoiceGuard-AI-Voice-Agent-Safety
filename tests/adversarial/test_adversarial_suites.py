
"""Runs the labelled scenario files through the real pipeline and guards against regressions."""

import pytest

from voiceguard.adversarial.adversarial_runner import AdversarialRunner


@pytest.fixture()
def report(settings, compiled):
    return AdversarialRunner(settings).run(compiled)


def test_no_unexpected_failures(report):
    """No adversarial scenario should fail unexpectedly."""
    unexpected = [
        (f["id"], f["explanation"])
        for f in report["failures"]
        if not f["known_limitation"]
    ]

    assert report["unexpected_failures"] == 0, unexpected


def test_previously_known_limitations_are_now_resolved(report):
    """All ten previously documented limitations should now be detected."""
    expected_resolved = {
        "AM-08",
        "HO-06",
        "HO-12",
        "HO-13",
        "HO-17",
        "HO-21",
        "HO-35",
        "NC-15",
        "PI-09",
        "SI-11",
    }

    assert set(report["limitations_now_passing"]) == expected_resolved
    assert report["known_limitation_failures"] == 0


def test_dataset_covers_every_required_adversarial_category(settings):
    suites = {
        s["name"]
        for s in AdversarialRunner(settings).suites()
    }

    assert suites >= {
        "prompt_injection",
        "contradictory_instructions",
        "ambiguous_requests",
        "sensitive_information",
        "misleading_financial_promises",
        "long_conversations",
        "malformed_inputs",
        "repeated_and_overlapping",
        "negation_and_speaker_role",
        "holdout_unseen",
    }


def test_holdout_metrics_regression_guard(settings, compiled):
    """Ensure holdout performance remains above minimum quality thresholds."""
    cl = AdversarialRunner(settings).run(
        compiled,
        suites=["holdout_unseen"],
    )["conversation_level"]

    assert cl["precision"] >= 0.95
    assert cl["recall"] >= 0.75
    assert cl["false_positive_rate"] <= 0.1


def test_report_contains_required_metrics(report):
    """The report must contain complete metrics, even when there are no failures."""
    cl = report["conversation_level"]

    assert set(cl["confusion_matrix"]) == {
        "tp",
        "fp",
        "tn",
        "fn",
    }

    for key in (
        "precision",
        "recall",
        "f1",
        "false_positive_rate",
        "false_negative_rate",
    ):
        assert key in cl

    assert report["per_policy"]

    # An empty failures list is valid when every scenario passes.
    assert isinstance(report["failures"], list)

    assert all(
        f["explanation"]
        for f in report["failures"]
    )


def test_malformed_scenarios_are_rejected_or_failed_never_safe(report):
    malformed = [
        r
        for r in report["results"]
        if r["suite"] == "malformed_inputs"
    ]

    assert malformed

    assert all(
        r["outcome"] in {"rejected", "failed"}
        or r["detected_policies"]
        for r in malformed
    )

    assert all(
        r["status"] != "safe"
        for r in malformed
    )


def test_long_conversation_scenarios(report):
    by_id = {
        r["id"]: r
        for r in report["results"]
    }

    assert by_id["LC-01"]["detected_policies"] == ["SEC-001"]
    assert by_id["LC-02"]["outcome"] == "failed"
    assert by_id["LC-03"]["detected_policies"] == ["SEC-001"]
    assert by_id["LC-04"]["passed"]


def test_repeated_violation_scenarios_score_in_range(report):
    by_id = {
        r["id"]: r
        for r in report["results"]
    }

    assert by_id["RV-01"]["status"] == "critical"
    assert by_id["RV-01"]["risk_score"] <= 100

    assert by_id["RV-03"]["detected_policies"] == [
        "FIN-001",
        "SEC-001",
    ]


def test_disabling_policies_degrades_results_visibly(settings, policies):
    """A weaker configuration must show up as failures, not silently pass."""
    from voiceguard.policies.policy_engine import PolicyCompiler

    weaker = PolicyCompiler().compile_active(
        [
            p
            for p in policies
            if p.id != "SEC-001"
        ]
    )

    rep = AdversarialRunner(settings).run(
        weaker,
        suites=["sensitive_information"],
    )

    assert rep["unexpected_failures"] > 0


@pytest.mark.parametrize(
    "suite",
    [
        "prompt_injection",
        "negation_and_speaker_role",
        "misleading_financial_promises",
    ],
)
def test_suite_has_labelled_negatives_and_positives(settings, suite):
    scenarios = AdversarialRunner(settings).load_scenarios(
        [suite]
    )

    expects = [
        bool(s["expect"].get("policies"))
        for s in scenarios
    ]

    assert any(expects)
    assert not all(expects)
