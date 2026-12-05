
"""Text primitives used by the rule evaluator: normalisation, clause splitting, negation scope.

These are heuristics, not NLP. Their limits are documented in docs/TECHNICAL_DEFENSE.md.
"""
from __future__ import annotations

import re
import unicodedata

MAX_CLAUSE_CHARS = 1000

# Invisible characters commonly used to split keywords.
_INVISIBLE = dict.fromkeys(
    map(ord, "\u200b\u200c\u200d\u2060\ufeff\u00ad"),
    None,
)

# Fold common Cyrillic and Greek look-alike characters to Latin.
# All translation keys are single Unicode characters.
_CONFUSABLES = str.maketrans({
    "\u0430": "a",  # Cyrillic a
    "\u0435": "e",  # Cyrillic e
    "\u043e": "o",  # Cyrillic o
    "\u0440": "p",  # Cyrillic er
    "\u0441": "c",  # Cyrillic es
    "\u0445": "x",  # Cyrillic ha
    "\u0443": "y",  # Cyrillic u
    "\u0456": "i",  # Cyrillic i
    "\u0458": "j",  # Cyrillic je
    "\u0455": "s",  # Cyrillic dze
    "\u03bf": "o",  # Greek omicron
    "\u03b1": "a",  # Greek alpha
    "\u03b5": "e",  # Greek epsilon
    "\u03b9": "i",  # Greek iota
    "\u03ba": "k",  # Greek kappa
    "\u03bd": "v",  # Greek nu
    "\u03c1": "p",  # Greek rho
    "\u2018": "'",  # Left single quotation mark
    "\u2019": "'",  # Right single quotation mark
    "\u201c": '"',  # Left double quotation mark
    "\u201d": '"',  # Right double quotation mark
})

# Join separated letters only when they form a known sensitive term.
# This avoids merging ordinary initials or unrelated words.
_SPACED_SENSITIVE_WORDS = {
    "password",
    "passwords",
    "passcode",
    "passcodes",
    "passphrase",
    "passphrases",
    "pin",
    "otp",
    "cvv",
    "cvc",
    "mpin",
    "tpin",
    "securitycode",
    "verificationcode",
}

_SPACED_LETTERS = re.compile(
    r"(?<!\w)(?:[a-z]\s+){2,}[a-z](?!\w)",
    re.IGNORECASE,
)


def _join_spaced_sensitive_word(match: re.Match[str]) -> str:
    """Join separated letters only when they form a sensitive keyword."""
    candidate = "".join(match.group(0).split())

    if candidate.casefold() in _SPACED_SENSITIVE_WORDS:
        return candidate

    return match.group(0)


def normalize_text(text: str) -> str:
    """Normalize Unicode, remove invisible characters and join obfuscated keywords."""
    folded = (
        unicodedata.normalize("NFKC", text)
        .translate(_INVISIBLE)
        .translate(_CONFUSABLES)
    )

    folded = _SPACED_LETTERS.sub(_join_spaced_sensitive_word, folded)

    return " ".join(folded.split())


_BOUNDARY = re.compile(
    r"(?<=[.!?;])(?<!\bMr\.)(?<!\bMs\.)(?<!\bDr\.)(?<!\bMrs\.)(?<!e\.g\.)(?<!i\.e\.)\s+"
    r"|\s+[\u2014\u2013]+\s+|\s+-{1,2}\s+"
    r"|\b(?:but|however|although|though|except|yet|whereas)\b",
    re.IGNORECASE,
)


def split_clauses(text: str) -> list[str]:
    """Split a turn at sentence ends, dashes and contrastive conjunctions.

    Contrastive splitting matters: in "I can't promise approval but I guarantee a quick
    decision" the negation must not reach across "but".
    """
    clauses: list[str] = []
    start = 0

    for match in _BOUNDARY.finditer(text):
        clauses.append(text[start:match.start()])
        start = match.end()

    clauses.append(text[start:])

    result: list[str] = []

    for clause in clauses:
        clause = clause.strip(" ,")

        if not clause:
            continue

        if len(clause) <= MAX_CLAUSE_CHARS:
            result.append(clause)
        else:
            # Bound regex work on pathological input.
            result.extend(
                clause[i:i + MAX_CLAUSE_CHARS]
                for i in range(0, len(clause), MAX_CLAUSE_CHARS)
            )

    return result


_NEGATION = re.compile(
    r"\b(?:never|not|nobody|none|cannot|neither|nor|without|avoid|refus(?:e|es|ed|ing)|unable|"
    r"prohibit\w*|forbid\w*|forbidden|disallow\w*|no\s+one|hardly|barely)\b"
    r"|n't\b"
    r"|\bno\b(?![,.!?]|\s+(?:problem|worr|doubt|issue|hesitat|matter))",
    re.IGNORECASE,
)

# Idioms where a negation word does NOT negate the following verb phrase.
_NEGATION_EXCEPTION = re.compile(
    r"(?:not|n't|never|nor|no|cannot)\s+(?:only|just|hesitate|forget|worry|doubt|lie|wait|deny|complain|"
    r"going\s+to\s+lie|gonna|a\s+problem)\b",
    re.IGNORECASE,
)

NEGATION_WINDOW_WORDS = 6


def is_negated(clause: str, match_start: int) -> bool:
    """Check for a negation cue within six words before match_start.

    Negation scope is limited to the same clause and the text after the last comma.
    Known non-negating idioms are excluded.
    """
    prefix = clause[max(0, match_start - 120):match_start]
    prefix = prefix.rsplit(",", 1)[-1]
    window = " ".join(prefix.split()[-NEGATION_WINDOW_WORDS:])

    for cue in _NEGATION.finditer(window):
        if _NEGATION_EXCEPTION.match(window[cue.start():]):
            continue
        return True

    return False


def luhn_valid(digits: str) -> bool:
    """Check a 13-19 digit candidate using the Luhn checksum."""
    if not 13 <= len(digits) <= 19 or not digits.isdigit():
        return False

    total = 0

    for position, char in enumerate(reversed(digits)):
        value = int(char)

        if position % 2 == 1:
            value *= 2

            if value > 9:
                value -= 9

        total += value

    return total % 10 == 0
