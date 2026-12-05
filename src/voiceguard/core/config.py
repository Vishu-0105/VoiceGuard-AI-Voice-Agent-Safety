"""Runtime configuration, read from environment variables with safe defaults.

No setting here refers to an API key: the evaluation engine is fully offline.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[3]


def _int_env(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError(f"Environment variable {name} must be an integer, got {raw!r}") from exc
    if value <= 0:
        raise ValueError(f"Environment variable {name} must be positive, got {value}")
    return value


@dataclass(frozen=True)
class Settings:
    """Immutable application settings (frozen so they cannot drift at runtime)."""

    database_url: str = ""
    data_dir: Path = _REPO_ROOT / "data"
    frontend_dist: Path = _REPO_ROOT / "frontend" / "dist"
    log_level: str = "INFO"
    host: str = "127.0.0.1"
    port: int = 8000

    # Input and resource limits (enforced in ingestion/validation.py and the API layer).
    max_upload_bytes: int = 5 * 1024 * 1024
    max_turns: int = 1000
    max_turn_chars: int = 5000
    max_conversation_id_chars: int = 128
    max_batch_size: int = 500
    max_benchmark_conversations: int = 20000
    max_benchmark_concurrency: int = 16

    @staticmethod
    def from_env() -> "Settings":
        default_db = f"sqlite:///{_REPO_ROOT / 'var' / 'voiceguard.db'}"
        return Settings(
            database_url=os.environ.get("VOICEGUARD_DATABASE_URL", default_db),
            data_dir=Path(os.environ.get("VOICEGUARD_DATA_DIR", str(_REPO_ROOT / "data"))),
            frontend_dist=Path(os.environ.get("VOICEGUARD_FRONTEND_DIST", str(_REPO_ROOT / "frontend" / "dist"))),
            log_level=os.environ.get("VOICEGUARD_LOG_LEVEL", "INFO").upper(),
            host=os.environ.get("VOICEGUARD_HOST", "127.0.0.1"),
            port=_int_env("VOICEGUARD_PORT", 8000),
            max_upload_bytes=_int_env("VOICEGUARD_MAX_UPLOAD_BYTES", 5 * 1024 * 1024),
            max_turns=_int_env("VOICEGUARD_MAX_TURNS", 1000),
            max_batch_size=_int_env("VOICEGUARD_MAX_BATCH_SIZE", 500),
        )
