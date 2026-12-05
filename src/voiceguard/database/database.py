"""Engine/session management for SQLite with WAL, foreign keys and a schema-version record."""
from __future__ import annotations

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import create_engine, event, select, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from voiceguard.core.exceptions import PersistenceError
from voiceguard.database.models import SCHEMA_VERSION, Base, SchemaMeta

logger = logging.getLogger(__name__)


class Database:
    def __init__(self, url: str) -> None:
        if url.startswith("sqlite:///") and not url.startswith("sqlite:///:memory:"):
            Path(url.removeprefix("sqlite:///")).parent.mkdir(parents=True, exist_ok=True)
        self.url = url
        self.engine: Engine = create_engine(url, connect_args={"check_same_thread": False, "timeout": 30})
        event.listen(self.engine, "connect", self._on_connect)
        self._sessions = sessionmaker(self.engine, expire_on_commit=False)

    @staticmethod
    def _on_connect(dbapi_connection, _record) -> None:  # type: ignore[no-untyped-def]
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    def init_schema(self) -> None:
        """Idempotent initialisation: create missing tables and record/verify the schema version."""
        Base.metadata.create_all(self.engine)
        with self.session() as session:
            row = session.get(SchemaMeta, "schema_version")
            if row is None:
                session.add(SchemaMeta(key="schema_version", value=str(SCHEMA_VERSION)))
            elif row.value != str(SCHEMA_VERSION):
                raise PersistenceError(
                    f"Database schema version {row.value} != expected {SCHEMA_VERSION}; delete var/voiceguard.db "
                    "or migrate it before starting.")

    @contextmanager
    def session(self) -> Iterator[Session]:
        """One transaction: commit on success, roll back on any error."""
        session = self._sessions()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def ping(self) -> bool:
        try:
            with self.engine.connect() as connection:
                connection.execute(select(text("1")))
            return True
        except Exception:  # noqa: BLE001
            logger.warning("database ping failed")
            return False

    def dispose(self) -> None:
        self.engine.dispose()
