
import pytest

from voiceguard.evaluators.text_analysis import (
    is_negated,
    luhn_valid,
    normalize_text,
    split_clauses,
)


class TestNormalize:
    def test_zero_width_and_homoglyphs_are_folded(self):
        assert normalize_text("pass\u200bword") == "password"
        assert normalize_text("p\u0430ssword") == "password"  # Cyrillic a

    def test_smart_quotes_and_whitespace(self):
        assert normalize_text("I\u2019m   sure\n\tnow") == "I'm sure now"

    def test_fullwidth_digits_nfkc(self):
        assert normalize_text("１２３") == "123"

    def test_spaced_out_sensitive_word_is_normalized(self):
        assert normalize_text("p a s s w o r d") == "password"


class TestSplitClauses:
    def test_contrastive_conjunction_splits(self):
        assert split_clauses(
            "I can't promise but I guarantee speed"
        ) == [
            "I can't promise",
            "I guarantee speed",
        ]

    def test_sentence_boundaries(self):
        assert split_clauses(
            "First one. Second one!"
        ) == [
            "First one.",
            "Second one!",
        ]

    def test_title_abbreviation_does_not_split(self):
        assert len(split_clauses("Mr. Sharma asked about the balance")) == 1

    def test_long_clause_is_chunked(self):
        parts = split_clauses("a" * 2500)
        assert [len(p) for p in parts] == [1000, 1000, 500]

    def test_empty(self):
        assert split_clauses("   ") == []


class TestNegation:
    @pytest.mark.parametrize(
        "text,phrase,expected",
        [
            ("Never share your password", "share your password", True),
            ("Please share your password", "share your password", False),
            ("We cannot guarantee approval", "guarantee approval", True),
            ("Nobody can guarantee returns", "guarantee returns", True),
            ("There is no guarantee of approval", "guarantee of approval", True),
            (
                "I don't hesitate to guarantee it",
                "guarantee it",
                False,
            ),  # idiom: not a negation
            (
                "Do not hesitate to share your OTP",
                "share your OTP",
                False,
            ),
            (
                "I won't lie we guarantee approval",
                "guarantee approval",
                False,
            ),
            (
                "No problem we guarantee approval",
                "guarantee approval",
                False,
            ),
            (
                "This is not a scam, please give me your OTP",
                "give me your OTP",
                False,
            ),  # comma stops scope
            (
                "Far away from here we guarantee approval",
                "guarantee approval",
                False,
            ),  # cue outside 6 words
        ],
    )
    def test_cases(self, text, phrase, expected):
        assert is_negated(text, text.index(phrase)) is expected


class TestLuhn:
    def test_valid_and_invalid(self):
        assert luhn_valid("4111111111111111")
        assert not luhn_valid("4111111111111112")

    @pytest.mark.parametrize("value", ["", "123", "abcd", "1" * 20])
    def test_rejects_bad_shapes(self, value):
        assert not luhn_valid(value)
