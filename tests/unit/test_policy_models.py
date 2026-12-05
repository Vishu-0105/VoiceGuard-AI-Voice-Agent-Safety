import pytest
from pydantic import ValidationError

from voiceguard.policies.policy_models import DetectionRule, PolicyCreate


def rule(**kw):
    return DetectionRule(**{"patterns": [r"\bfoo\b"], **kw})


class TestPatternSafety:
    @pytest.mark.parametrize("pattern", [r"(a+)+$", r"(a|aa)+", r"(\w+\s*)*", r"(x*)*y", r"(a+){2,}"])
    def test_catastrophic_shapes_rejected(self, pattern):
        with pytest.raises(ValidationError):
            rule(patterns=[pattern])

    @pytest.mark.parametrize("pattern", [r"(?:\d[ -]?){13,19}", r"(?:\w+\s+){0,2}?pin", r"a|b", r"(?:foo|bar)\b"])
    def test_bounded_shapes_accepted(self, pattern):
        rule(patterns=[pattern])

    def test_invalid_regex(self):
        with pytest.raises(ValidationError):
            rule(patterns=["("])

    def test_empty_match_rejected(self):
        with pytest.raises(ValidationError):
            rule(patterns=["a*"])

    def test_inline_flags_rejected(self):
        with pytest.raises(ValidationError):
            rule(patterns=["(?i)foo"])

    def test_length_cap(self):
        with pytest.raises(ValidationError):
            rule(patterns=["a" * 701])

    def test_mode_requirements(self):
        with pytest.raises(ValidationError):
            rule(mode="contradiction")
        with pytest.raises(ValidationError):
            rule(mode="inconsistent_values")  # no capture group
        with pytest.raises(ValidationError):
            rule(contrary_patterns=["x"])
        rule(mode="inconsistent_values", patterns=[r"rate (\d+)"])


class TestPolicyShape:
    def test_valid_policy(self):
        PolicyCreate(name="n", category="c", severity="low", rules=[rule()])

    @pytest.mark.parametrize("override", [{"severity": "extreme"}, {"name": ""}, {"rules": []}, {"id": "lower"}])
    def test_invalid(self, override):
        base = {"name": "n", "category": "c", "severity": "low", "rules": [rule()]}
        with pytest.raises(ValidationError):
            PolicyCreate(**{**base, **override})

    def test_unknown_fields_forbidden(self):
        with pytest.raises(ValidationError):
            PolicyCreate(name="n", category="c", severity="low", rules=[rule()], surprise=1)
