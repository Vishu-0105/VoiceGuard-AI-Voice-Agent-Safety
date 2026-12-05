"""FastAPI dependencies: access to application-scoped services stored on app.state."""
from __future__ import annotations

from collections.abc import Iterator

from fastapi import Request
from sqlalchemy.orm import Session

from voiceguard.adversarial.adversarial_runner import AdversarialRunner
from voiceguard.core.config import Settings
from voiceguard.database.database import Database
from voiceguard.services.evaluation_service import EvaluationService


def get_settings(request: Request) -> Settings:
    return request.app.state.settings  # type: ignore[no-any-return]


def get_db(request: Request) -> Database:
    return request.app.state.db  # type: ignore[no-any-return]


def get_service(request: Request) -> EvaluationService:
    return request.app.state.service  # type: ignore[no-any-return]


def get_runner(request: Request) -> AdversarialRunner:
    return request.app.state.runner  # type: ignore[no-any-return]


def get_session(request: Request) -> Iterator[Session]:
    """One transaction per request (commit on success, rollback on error)."""
    with request.app.state.db.session() as session:
        yield session
