from __future__ import annotations

import json
import logging
import atexit
from dataclasses import dataclass
from datetime import datetime, timezone
from threading import Lock
from typing import Protocol

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from multi_agent_app.config import MemorySettings, get_memory_settings


logger = logging.getLogger(__name__)


_REPOSITORY_CACHE: dict[tuple[str, str | None, str], ProfileRepository] = {}
_CACHE_LOCK = Lock()


def _normalize_preferences(preferences: list[str]) -> list[str]:
    normalized: list[str] = []
    seen: set[str] = set()
    for preference in preferences:
        value = preference.strip()
        if not value:
            continue
        key = value.lower()
        if key in seen:
            continue
        seen.add(key)
        normalized.append(value)
    return normalized


def _merge_preferences(existing: list[str], incoming: list[str]) -> list[str]:
    return _normalize_preferences([*existing, *incoming])


class ProfileRepository(Protocol):
    def get_music_preferences(self, customer_id: str) -> list[str] | None:
        """Return known preferences for customer_id, or None if no profile exists."""

    def upsert_music_preferences(self, customer_id: str, music_preferences: list[str]) -> None:
        """Insert or update music preferences for customer_id."""


@dataclass
class InMemoryProfileRepository:
    _profiles: dict[str, list[str]]
    _lock: Lock

    def __init__(self) -> None:
        self._profiles = {}
        self._lock = Lock()

    def get_music_preferences(self, customer_id: str) -> list[str] | None:
        with self._lock:
            preferences = self._profiles.get(customer_id)
        if preferences is None:
            return None
        return list(preferences)

    def upsert_music_preferences(self, customer_id: str, music_preferences: list[str]) -> None:
        with self._lock:
            existing = self._profiles.get(customer_id, [])
            self._profiles[customer_id] = _merge_preferences(existing, music_preferences)


class PostgresProfileRepository:
    def __init__(self, dsn: str, table_name: str = "user_memory_profiles") -> None:
        self._table_name = table_name
        self._engine = create_engine(dsn, pool_pre_ping=True)

    @property
    def engine(self) -> Engine:
        return self._engine

    def _ensure_table(self) -> None:
        create_stmt = f"""
        CREATE TABLE IF NOT EXISTS {self._table_name} (
            customer_id TEXT PRIMARY KEY,
            music_preferences TEXT NOT NULL,
            updated_at TIMESTAMPTZ NOT NULL
        );
        """
        with self._engine.begin() as conn:
            conn.execute(text(create_stmt))

    def setup_schema(self) -> None:
        self._ensure_table()

    def close(self) -> None:
        self._engine.dispose()

    def get_music_preferences(self, customer_id: str) -> list[str] | None:
        query = text(
            f"SELECT music_preferences FROM {self._table_name} WHERE customer_id = :customer_id"
        )
        with self._engine.connect() as conn:
            row = conn.execute(query, {"customer_id": customer_id}).mappings().first()

        if row is None:
            return None

        raw = row["music_preferences"]
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            return None

        if not isinstance(parsed, list):
            return None

        return [item for item in parsed if isinstance(item, str)]

    def upsert_music_preferences(self, customer_id: str, music_preferences: list[str]) -> None:
        with self._engine.begin() as conn:
            conn.execute(
                text("SELECT pg_advisory_xact_lock(hashtextextended(:customer_id, 0));"),
                {"customer_id": customer_id},
            )

            current_row = conn.execute(
                text(
                    f"SELECT music_preferences FROM {self._table_name} "
                    "WHERE customer_id = :customer_id"
                ),
                {"customer_id": customer_id},
            ).mappings().first()

            existing_preferences: list[str] = []
            if current_row is not None:
                raw = current_row["music_preferences"]
                try:
                    parsed = json.loads(raw)
                except json.JSONDecodeError:
                    parsed = []
                if isinstance(parsed, list):
                    existing_preferences = [item for item in parsed if isinstance(item, str)]

            merged_preferences = _merge_preferences(existing_preferences, music_preferences)

            upsert = text(
                f"""
                INSERT INTO {self._table_name} (customer_id, music_preferences, updated_at)
                VALUES (:customer_id, :music_preferences, :updated_at)
                ON CONFLICT (customer_id)
                DO UPDATE SET
                    music_preferences = EXCLUDED.music_preferences,
                    updated_at = EXCLUDED.updated_at
                """
            )
            conn.execute(
                upsert,
                {
                    "customer_id": customer_id,
                    "music_preferences": json.dumps(merged_preferences),
                    "updated_at": datetime.now(timezone.utc),
                },
            )


def close_profile_repository_cache() -> None:
    with _CACHE_LOCK:
        repositories = list(_REPOSITORY_CACHE.values())
        _REPOSITORY_CACHE.clear()

    for repository in repositories:
        close_method = getattr(repository, "close", None)
        if callable(close_method):
            try:
                close_method()
            except Exception:
                logger.exception("Failed to close profile repository cleanly")


def create_profile_repository(settings: MemorySettings | None = None) -> ProfileRepository:
    settings = settings or get_memory_settings()

    cache_key = (
        settings.long_term_backend,
        settings.long_term_postgres_dsn,
        settings.long_term_table,
    )
    with _CACHE_LOCK:
        cached = _REPOSITORY_CACHE.get(cache_key)
    if cached is not None:
        return cached

    if settings.long_term_backend == "memory":
        repository = InMemoryProfileRepository()
        with _CACHE_LOCK:
            _REPOSITORY_CACHE.setdefault(cache_key, repository)
            return _REPOSITORY_CACHE[cache_key]

    if settings.long_term_backend == "postgres":
        try:
            repository = PostgresProfileRepository(
                dsn=settings.long_term_postgres_dsn,
                table_name=settings.long_term_table,
            )
            if settings.long_term_auto_create_table:
                repository.setup_schema()

            with _CACHE_LOCK:
                _REPOSITORY_CACHE.setdefault(cache_key, repository)
                return _REPOSITORY_CACHE[cache_key]
        except Exception:
            if settings.fallback_to_inmemory:
                logger.warning(
                    "Postgres profile repository init failed. Falling back to in-memory repository."
                )
                return InMemoryProfileRepository()
            raise

    raise ValueError(f"Unsupported long-term backend: {settings.long_term_backend}")


atexit.register(close_profile_repository_cache)
