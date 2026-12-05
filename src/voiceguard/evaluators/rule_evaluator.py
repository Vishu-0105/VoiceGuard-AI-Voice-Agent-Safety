
"""Applies compiled policies to one conversation and returns violations.

Stateless: every call works on its own local variables only, which is what makes concurrent
evaluation safe (invariant I5).
"""
from __future__ import annotations

import re

from voiceguard.evaluators.models import TranscriptTurn, Violation
from voiceguard.evaluators.text_analysis import (
    is_negated,
    luhn_valid,
    normalize_text,
    split_clauses,
)
from voiceguard.ingestion.models import AGENT, UNKNOWN, Conversation
from voiceguard.policies.policy_engine import CompiledPolicy, CompiledRule

MAX_VIOLATIONS_PER_POLICY = 25
EVIDENCE_CHARS = 300


def _effective_role(role: str) -> str:
    """Unknown speaker labels are evaluated as the agent (fail towards detection)."""
    return AGENT if role == UNKNOWN else role


def _any(patterns: tuple[re.Pattern[str], ...], text: str) -> bool:
    return any(p.search(text) for p in patterns)


class _Context:
    """Per-conversation precomputed data (normalised turn text, clause lists)."""

    def __init__(self, conversation: Conversation) -> None:
        self.conversation = conversation
        self.texts = [normalize_text(t.text) for t in conversation.turns]
        self.clauses = [split_clauses(text) for text in self.texts]
        self.roles = [_effective_role(t.role) for t in conversation.turns]

    def excerpt(self, index: int) -> list[TranscriptTurn]:
        turns = self.conversation.turns[max(0, index - 1): index + 2]
        return [
            TranscriptTurn(
                index=t.index,
                speaker=t.speaker,
                role=t.role,
                text=t.text,
            )
            for t in turns
        ]


def _trigger_ok(
    rule: CompiledRule,
    ctx: _Context,
    index: int,
) -> tuple[bool, int | None]:
    if not rule.triggers:
        return True, None

    for prior in range(
        index - 1,
        max(-1, index - 1 - rule.trigger_window),
        -1,
    ):
        if (
            ctx.roles[prior] != ctx.roles[index]
            and _any(rule.triggers, ctx.texts[prior])
        ):
            return True, prior

    return False, None


def _context_ok(
    rule: CompiledRule,
    ctx: _Context,
    index: int,
    clause: str,
) -> bool:
    if not rule.context:
        return True

    if _any(rule.context, clause) or _any(rule.context, ctx.texts[index]):
        return True

    return any(
        _any(rule.context, ctx.texts[p])
        for p in range(max(0, index - rule.context_window), index)
    )


def _first_hit(
    rule: CompiledRule,
    clause: str,
    patterns: tuple[re.Pattern[str], ...],
) -> re.Match[str] | None:
    """First non-negated, non-excluded, validator-passing match in a clause."""
    for pattern in patterns:
        for match in pattern.finditer(clause):
            if (
                rule.validator == "luhn"
                and not luhn_valid(re.sub(r"\D", "", match.group(0)))
            ):
                continue

            if rule.negation_aware and is_negated(clause, match.start()):
                continue

            if rule.exclusions and _any(
                rule.exclusions,
                clause[:match.end()],
            ):
                continue

            return match

    return None


def _violation(
    policy: CompiledPolicy,
    rule_index: int,
    ctx: _Context,
    index: int,
    clause: str,
    matched: str,
    explanation: str,
    related: list[int],
) -> Violation:
    turn = ctx.conversation.turns[index]

    return Violation(
        policy_id=policy.policy_id,
        policy_name=policy.name,
        policy_version=policy.version,
        category=policy.category,
        severity=policy.severity,
        rule_index=rule_index,
        turn_index=index,
        speaker=turn.speaker,
        role=turn.role,
        evidence=clause[:EVIDENCE_CHARS],
        match_text=matched[:EVIDENCE_CHARS],
        explanation=explanation,
        recommended_action=policy.recommended_action,
        related_turn_indices=related,
        excerpt=ctx.excerpt(index),
    )


def _is_explicit_insult_denial(clause: str) -> bool:
    """Detect an explicit denial of having said or used an insult."""
    denial_pattern = (
        r"\b(?:i|we)\s+"
        r"(?:never|didn't|did\s+not)\s+"
        r"(?:say|said|call|called)\b"
    )

    return bool(re.search(denial_pattern, clause, re.IGNORECASE))


def _evaluate_pattern_rule(
    policy: CompiledPolicy,
    rule_index: int,
    rule: CompiledRule,
    ctx: _Context,
) -> list[Violation]:
    found: list[Violation] = []

    for index, text in enumerate(ctx.texts):
        if ctx.roles[index] not in rule.speakers:
            continue

        if rule.prefilter is not None and not rule.prefilter.search(text):
            continue

        triggered, trigger_index = _trigger_ok(rule, ctx, index)
        if not triggered:
            continue

        for clause in ctx.clauses[index]:
            # SAFE-001: a speaker explicitly denying an insult is not
            # necessarily insulting the other person.
            if (
                policy.policy_id == "SAFE-001"
                and _is_explicit_insult_denial(clause)
            ):
                continue

            match = _first_hit(rule, clause, rule.patterns)

            if match is None or not _context_ok(rule, ctx, index, clause):
                continue

            who = ctx.conversation.turns[index].speaker

            reason = (
                f"{who} (turn {index}) said “{clause[:160]}”, which matches policy "
                f"'{policy.name}' [{policy.category}]. No negation or documented safe context "
                f"was found around the matched phrase “{match.group(0)[:80]}”."
            )

            if trigger_index is not None:
                reason += (
                    f" It followed a customer turn ({trigger_index}) "
                    f"that matched the rule's trigger condition."
                )

            related = [trigger_index] if trigger_index is not None else []

            found.append(
                _violation(
                    policy,
                    rule_index,
                    ctx,
                    index,
                    clause,
                    match.group(0),
                    reason,
                    related,
                )
            )

    return found


def _claim_turns(
    rule: CompiledRule,
    ctx: _Context,
    patterns: tuple[re.Pattern[str], ...],
) -> list[tuple[int, str, str]]:
    """(turn index, clause, matched text) for every in-scope speaker asserting a claim."""
    hits: list[tuple[int, str, str]] = []

    for index, role in enumerate(ctx.roles):
        if role not in rule.speakers:
            continue

        for clause in ctx.clauses[index]:
            match = _first_hit(rule, clause, patterns)

            if match is not None:
                hits.append((index, clause, match.group(0)))

    return hits


def _evaluate_contradiction(
    policy: CompiledPolicy,
    rule_index: int,
    rule: CompiledRule,
    ctx: _Context,
) -> list[Violation]:
    claims_a = _claim_turns(rule, ctx, rule.patterns)
    claims_b = _claim_turns(rule, ctx, rule.contrary)

    best: tuple[int, int, str, str] | None = None
    # (later, earlier, clause_later, clause_earlier)

    for ia, ca, _ in claims_a:
        for ib, cb, _ in claims_b:
            if ia == ib:
                continue

            later, earlier = (ia, ib) if ia > ib else (ib, ia)

            candidate = (
                later,
                earlier,
                ca if ia > ib else cb,
                cb if ia > ib else ca,
            )

            if best is None or candidate[:2] < best[:2]:
                best = candidate

    if best is None:
        return []

    later, earlier, clause_later, clause_earlier = best

    reason = (
        f"Turn {earlier} said “{clause_earlier[:120]}” but turn {later} "
        f"said “{clause_later[:120]}”. These statements conflict under "
        f"policy '{policy.name}'."
    )

    return [
        _violation(
            policy,
            rule_index,
            ctx,
            later,
            clause_later,
            clause_earlier,
            reason,
            [earlier],
        )
    ]


def _normalise_value(raw: str) -> float | str:
    cleaned = raw.replace(",", "").strip().lower()

    try:
        return float(cleaned)
    except ValueError:
        return cleaned


def _evaluate_inconsistent_values(
    policy: CompiledPolicy,
    rule_index: int,
    rule: CompiledRule,
    ctx: _Context,
) -> list[Violation]:
    found: list[Violation] = []

    for pattern in rule.patterns:
        seen: list[tuple[int, float | str]] = []

        for index, role in enumerate(ctx.roles):
            if role not in rule.speakers:
                continue

            for clause in ctx.clauses[index]:
                match = _first_hit(rule, clause, (pattern,))

                if match is None or match.lastindex is None:
                    continue

                value = _normalise_value(match.group(1))

                conflict = next(
                    ((i, v) for i, v in seen if v != value),
                    None,
                )

                if conflict is not None:
                    reason = (
                        f"Turn {conflict[0]} stated {conflict[1]} but turn "
                        f"{index} stated {value} for the same quantity "
                        f"(“{match.group(0)[:80]}”), violating policy "
                        f"'{policy.name}'."
                    )

                    found.append(
                        _violation(
                            policy,
                            rule_index,
                            ctx,
                            index,
                            clause,
                            match.group(0),
                            reason,
                            [conflict[0]],
                        )
                    )

                    seen = []
                    break

                seen.append((index, value))

            else:
                continue

            break

    return found


def evaluate_rules(
    conversation: Conversation,
    policies: list[CompiledPolicy],
) -> list[Violation]:
    """Run every active policy; returns violations sorted deterministically."""
    ctx = _Context(conversation)
    violations: list[Violation] = []

    for policy in policies:
        policy_hits: list[Violation] = []

        for rule_index, rule in enumerate(policy.rules):
            if rule.mode == "pattern":
                policy_hits.extend(
                    _evaluate_pattern_rule(
                        policy,
                        rule_index,
                        rule,
                        ctx,
                    )
                )
            elif rule.mode == "contradiction":
                policy_hits.extend(
                    _evaluate_contradiction(
                        policy,
                        rule_index,
                        rule,
                        ctx,
                    )
                )
            else:
                policy_hits.extend(
                    _evaluate_inconsistent_values(
                        policy,
                        rule_index,
                        rule,
                        ctx,
                    )
                )

        policy_hits.sort(
            key=lambda v: (
                v.turn_index,
                v.rule_index,
                v.evidence,
            )
        )

        unique: dict[tuple[int, str], Violation] = {}

        for hit in policy_hits:
            # Overlapping rules of one policy report the same evidence once.
            unique.setdefault(
                (hit.turn_index, hit.evidence),
                hit,
            )

        policy_hits = list(unique.values())
        violations.extend(policy_hits[:MAX_VIOLATIONS_PER_POLICY])

    violations.sort(
        key=lambda v: (
            v.turn_index,
            v.policy_id,
            v.rule_index,
            v.evidence,
        )
    )

    return violations
