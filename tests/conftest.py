"""Shared fixtures. Every test gets its own SQLite file, so tests never share state."""
from __future__ import annotations

import dataclasses
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from voiceguard.api.app import create_app
from voiceguard.core.config import Settings
from voiceguard.database.database import Database
from voiceguard.evaluators.models import EvaluationResult
from voiceguard.evaluators.safety_evaluator import SafetyEvaluator
from voiceguard.ingestion.transcript_parser import parse_transcript
from voiceguard.policies import policy_manager
from voiceguard.policies.default_policies import default_policies
from voiceguard.policies.policy_engine import CompiledPolicy, PolicyCompiler
from voiceguard.policies.policy_models import Policy
from voiceguard.services.evaluation_service import EvaluationService


@pytest.fixture()
def settings(tmp_path) -> Settings:  # type: ignore[no-untyped-def]
    return dataclasses.replace(Settings.from_env(), database_url=f"sqlite:///{tmp_path / 'test.db'}",
                               frontend_dist=tmp_path / "no-dist")


@pytest.fixture()
def policies() -> list[Policy]:
    return [Policy(**p.model_dump(), builtin=True) for p in default_policies()]


@pytest.fixture()
def compiled(policies: list[Policy]) -> list[CompiledPolicy]:
    return PolicyCompiler().compile_active(policies)


@pytest.fixture()
def evaluator() -> SafetyEvaluator:
    return SafetyEvaluator()


@pytest.fixture()
def evaluate_text(settings: Settings, compiled: list[CompiledPolicy], evaluator: SafetyEvaluator):  # type: ignore[no-untyped-def]
    """evaluate_text("Agent: ...\nCustomer: ...") -> EvaluationResult (no database)."""

    def _evaluate(text: str) -> EvaluationResult:
        return evaluator.evaluate(parse_transcript(text, "t", settings), compiled)

    return _evaluate


@pytest.fixture()
def db(settings: Settings) -> Iterator[Database]:
    database = Database(settings.database_url)
    database.init_schema()
    with database.session() as session:
        policy_manager.seed_defaults(session)
    yield database
    database.dispose()


@pytest.fixture()
def service(db: Database, settings: Settings) -> EvaluationService:
    return EvaluationService(db, settings)


@pytest.fixture()
def client(settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(settings)) as test_client:
        yield test_client
