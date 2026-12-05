"""Policy lifecycle: seeding defaults, create, update, enable/disable, with version bumps.

Every change increments `version`, and every evaluation records the (id, version) pairs it used,
so an audit can state exactly which policy text produced a verdict (invariant I4).
"""
from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from voiceguard.core.exceptions import ValidationFailure
from voiceguard.database import repository
from voiceguard.policies.default_policies import default_policies
from voiceguard.policies.policy_models import Policy, PolicyBase, PolicyCreate


def seed_defaults(session: Session) -> int:
    """Install the default policies when the table is empty; returns the number inserted."""
    if repository.count_policies(session) > 0:
        return 0
    defaults = default_policies()
    for item in defaults:
        repository.upsert_policy(session, Policy(**item.model_dump(), builtin=True))  # type: ignore[arg-type]
    return len(defaults)


def create_policy(session: Session, data: PolicyCreate) -> Policy:
    policy_id = data.id or f"CUS-{uuid.uuid4().hex[:6].upper()}"
    if repository.policy_exists(session, policy_id):
        raise ValidationFailure(f"policy {policy_id} already exists")
    payload = data.model_dump(exclude={"id"})
    policy = Policy(id=policy_id, version=1, builtin=False, **payload)
    repository.upsert_policy(session, policy)
    return repository.get_policy(session, policy_id)


def update_policy(session: Session, policy_id: str, data: PolicyBase) -> Policy:
    current = repository.get_policy(session, policy_id)
    updated = Policy(id=current.id, version=current.version + 1, builtin=current.builtin, **data.model_dump())
    repository.upsert_policy(session, updated)
    return repository.get_policy(session, policy_id)


def set_enabled(session: Session, policy_id: str, enabled: bool) -> Policy:
    current = repository.get_policy(session, policy_id)
    if current.enabled == enabled:
        return current
    payload = current.model_dump(exclude={"id", "version", "builtin", "updated_at"})
    payload["enabled"] = enabled
    updated = Policy(id=current.id, version=current.version + 1, builtin=current.builtin, **payload)
    repository.upsert_policy(session, updated)
    return repository.get_policy(session, policy_id)
