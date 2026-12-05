"""FastAPI application factory. Serves the JSON API and the built React frontend from one process."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse

from voiceguard import __version__
from voiceguard.adversarial.adversarial_runner import AdversarialRunner
from voiceguard.api.middleware import BodySizeLimitMiddleware, SecurityHeadersMiddleware
from voiceguard.api.routes import adversarial, analytics, benchmarks, evaluations, health, policies, reports, samples
from voiceguard.core.config import Settings
from voiceguard.core.exceptions import (InvariantViolation, NotFoundError, PersistenceError, ValidationFailure)
from voiceguard.core.logging import configure_logging, log_event
from voiceguard.database.database import Database
from voiceguard.policies import policy_manager
from voiceguard.services.evaluation_service import EvaluationService

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    configure_logging(settings.log_level)
    db = Database(settings.database_url)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        db.init_schema()
        with db.session() as session:
            seeded = policy_manager.seed_defaults(session)
        log_event(logger, "voiceguard started", version=__version__, seeded_policies=seeded)
        yield
        db.dispose()

    app = FastAPI(title="VoiceGuard API", version=__version__, lifespan=lifespan,
                  description="Offline, rule-based safety and invariant verification for AI voice-agent conversations. "
                              "No API key is required by any endpoint.")
    app.state.settings, app.state.db = settings, db
    app.state.service = EvaluationService(db, settings)
    app.state.runner = AdversarialRunner(settings)

    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(BodySizeLimitMiddleware, max_bytes=settings.max_upload_bytes + 1024 * 1024)

    @app.exception_handler(ValidationFailure)
    async def _validation(_req: Request, exc: ValidationFailure) -> JSONResponse:
        return JSONResponse({"detail": str(exc)}, status_code=422)

    @app.exception_handler(RequestValidationError)
    async def _request_validation(_req: Request, exc: RequestValidationError) -> JSONResponse:
        errors = [{"loc": [str(p) for p in e["loc"]], "msg": e["msg"]} for e in exc.errors()]
        return JSONResponse({"detail": "Invalid request.", "errors": errors}, status_code=422)

    @app.exception_handler(NotFoundError)
    async def _not_found(_req: Request, exc: NotFoundError) -> JSONResponse:
        return JSONResponse({"detail": str(exc)}, status_code=404)

    @app.exception_handler(PersistenceError)
    async def _persistence(_req: Request, exc: PersistenceError) -> JSONResponse:
        logger.error("persistence error: %s", exc)
        return JSONResponse({"detail": "Storage is unavailable. The evaluation was NOT recorded; please retry."}, status_code=503)

    @app.exception_handler(InvariantViolation)
    async def _invariant(_req: Request, exc: InvariantViolation) -> JSONResponse:
        logger.error("invariant violation: %s", exc.invariant_id)
        return JSONResponse({"detail": f"Internal consistency check {exc.invariant_id} failed."}, status_code=500)

    @app.exception_handler(Exception)
    async def _unhandled(_req: Request, exc: Exception) -> JSONResponse:
        logger.error("unhandled error: %s", type(exc).__name__)
        return JSONResponse({"detail": "Internal server error."}, status_code=500)

    for module in (health, policies, evaluations, analytics, samples, adversarial, benchmarks, reports):
        app.include_router(module.router)

    _mount_frontend(app, settings.frontend_dist)
    return app


def _mount_frontend(app: FastAPI, dist: Path) -> None:
    """Serve the built SPA with an index.html fallback for client-side routes."""
    index = dist / "index.html"

    @app.get("/{path:path}", include_in_schema=False, response_model=None)
    def spa(path: str) -> FileResponse | JSONResponse:
        if path.startswith("api/"):
            return JSONResponse({"detail": "Not found."}, status_code=404)
        if not index.is_file():
            return JSONResponse({"detail": "Frontend not built. Run `make frontend` (or `make run`). API docs: /docs"},
                                status_code=503)
        candidate = (dist / path).resolve()
        if path and candidate.is_file() and dist.resolve() in candidate.parents:
            return FileResponse(candidate)
        return FileResponse(index)
