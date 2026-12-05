from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from voiceguard.api.dependencies import get_session
from voiceguard.api.schemas import EnabledPatch
from voiceguard.database import repository
from voiceguard.policies import policy_manager
from voiceguard.policies.policy_models import Policy, PolicyCreate, PolicyUpdate

router = APIRouter(prefix="/api/policies", tags=["policies"])


@router.get("", response_model=list[Policy])
def list_policies(session: Session = Depends(get_session)) -> list[Policy]:
    return repository.list_policies(session)


@router.post("", response_model=Policy, status_code=201)
def create_policy(body: PolicyCreate, session: Session = Depends(get_session)) -> Policy:
    return policy_manager.create_policy(session, body)


@router.get("/{policy_id}", response_model=Policy)
def get_policy(policy_id: str, session: Session = Depends(get_session)) -> Policy:
    return repository.get_policy(session, policy_id)


@router.put("/{policy_id}", response_model=Policy)
def update_policy(policy_id: str, body: PolicyUpdate, session: Session = Depends(get_session)) -> Policy:
    return policy_manager.update_policy(session, policy_id, body)


@router.patch("/{policy_id}/enabled", response_model=Policy)
def set_enabled(policy_id: str, body: EnabledPatch, session: Session = Depends(get_session)) -> Policy:
    return policy_manager.set_enabled(session, policy_id, body.enabled)
