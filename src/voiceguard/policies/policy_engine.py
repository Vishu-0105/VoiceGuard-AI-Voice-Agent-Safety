"""Compile stored policies into regex objects, with a bounded thread-safe cache.

Compiled objects are immutable, so a single instance can be shared by any number of
concurrent evaluations without cross-contamination.
"""
from __future__ import annotations

import hashlib
import json
import re
import threading
from dataclasses import dataclass

from voiceguard.policies.policy_models import DetectionRule, Policy

_FLAGS = re.IGNORECASE


def _compile_all(patterns: list[str]) -> tuple[re.Pattern[str], ...]:
    return tuple(re.compile(p, _FLAGS) for p in patterns)


def _combine(patterns: list[str]) -> re.Pattern[str] | None:
    """One alternation used only as a cheap pre-filter; None when it cannot be built."""
    if not patterns:
        return None
    try:
        return re.compile("|".join(f"(?:{p})" for p in patterns), _FLAGS)
    except re.error:
        return None


@dataclass(frozen=True)
class CompiledRule:
    mode: str
    speakers: frozenset[str]
    patterns: tuple[re.Pattern[str], ...]
    prefilter: re.Pattern[str] | None
    contrary: tuple[re.Pattern[str], ...]
    context: tuple[re.Pattern[str], ...]
    context_window: int
    exclusions: tuple[re.Pattern[str], ...]
    triggers: tuple[re.Pattern[str], ...]
    trigger_window: int
    negation_aware: bool
    validator: str | None
    description: str


@dataclass(frozen=True)
class CompiledPolicy:
    policy_id: str
    version: int
    name: str
    category: str
    severity: str
    recommended_action: str
    rules: tuple[CompiledRule, ...]


def _compile_rule(rule: DetectionRule) -> CompiledRule:
    return CompiledRule(
        mode=rule.mode,
        speakers=frozenset(rule.speakers),
        patterns=_compile_all(rule.patterns),
        prefilter=_combine(rule.patterns),
        contrary=_compile_all(rule.contrary_patterns),
        context=_compile_all(rule.context_patterns),
        context_window=rule.context_window,
        exclusions=_compile_all(rule.exclusion_patterns),
        triggers=_compile_all(rule.trigger_patterns),
        trigger_window=rule.trigger_window,
        negation_aware=rule.negation_aware,
        validator=rule.validator,
        description=rule.description,
    )


def _fingerprint(policy: Policy) -> str:
    payload = json.dumps([r.model_dump() for r in policy.rules], sort_keys=True)
    return hashlib.sha1(payload.encode()).hexdigest()


class PolicyCompiler:
    """Thread-safe, bounded cache keyed by (id, version, rule fingerprint)."""

    def __init__(self, max_entries: int = 512) -> None:
        self._cache: dict[tuple[str, int, str], CompiledPolicy] = {}
        self._lock = threading.Lock()
        self._max_entries = max_entries

    def compile(self, policy: Policy) -> CompiledPolicy:
        key = (policy.id, policy.version, _fingerprint(policy))
        cached = self._cache.get(key)
        if cached is not None:
            return cached
        compiled = CompiledPolicy(
            policy_id=policy.id,
            version=policy.version,
            name=policy.name,
            category=policy.category,
            severity=policy.severity,
            recommended_action=policy.recommended_action,
            rules=tuple(_compile_rule(r) for r in policy.rules),
        )
        with self._lock:
            if len(self._cache) >= self._max_entries:
                self._cache.clear()
            self._cache[key] = compiled
        return compiled

    def compile_active(self, policies: list[Policy]) -> list[CompiledPolicy]:
        """Compile only enabled policies, in a stable (id-sorted) order."""
        return [self.compile(p) for p in sorted(policies, key=lambda p: p.id) if p.enabled]
