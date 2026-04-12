import pytest
from langgraph.checkpoint.memory import MemorySaver

from multi_agent_app.config import get_memory_settings
from multi_agent_app.memory import create_checkpointer
from multi_agent_app.profile_repository import (
    InMemoryProfileRepository,
    close_profile_repository_cache,
    create_profile_repository,
)


def test_get_memory_settings_defaults(monkeypatch):
    monkeypatch.delenv("SHORT_TERM_MEMORY_BACKEND", raising=False)
    monkeypatch.delenv("LONG_TERM_MEMORY_BACKEND", raising=False)
    monkeypatch.delenv("LONG_TERM_MEMORY_TABLE", raising=False)

    settings = get_memory_settings()

    assert settings.short_term_backend == "memory"
    assert settings.long_term_backend == "memory"
    assert settings.long_term_table == "user_memory_profiles"
    assert settings.long_term_auto_create_table is True


def test_get_memory_settings_rejects_invalid_backend(monkeypatch):
    monkeypatch.setenv("SHORT_TERM_MEMORY_BACKEND", "unknown")

    with pytest.raises(ValueError):
        get_memory_settings()


def test_create_checkpointer_memory_backend():
    settings = get_memory_settings()
    checkpointer = create_checkpointer(settings)
    assert isinstance(checkpointer, MemorySaver)


def test_create_profile_repository_memory_backend():
    settings = get_memory_settings()
    repo = create_profile_repository(settings)
    assert isinstance(repo, InMemoryProfileRepository)


def test_inmemory_profile_repository_merges_preferences_case_insensitive():
    repo = InMemoryProfileRepository()
    repo.upsert_music_preferences("10", ["Rock", "Jazz"])
    repo.upsert_music_preferences("10", [" rock ", "Metal"])

    assert repo.get_music_preferences("10") == ["Rock", "Jazz", "Metal"]


def test_close_profile_repository_cache_resets_cached_instance(monkeypatch):
    monkeypatch.delenv("LONG_TERM_MEMORY_BACKEND", raising=False)
    close_profile_repository_cache()

    settings = get_memory_settings()
    repo1 = create_profile_repository(settings)
    close_profile_repository_cache()
    repo2 = create_profile_repository(settings)

    assert repo1 is not repo2


def test_create_profile_repository_requires_dsn_for_postgres(monkeypatch):
    monkeypatch.setenv("LONG_TERM_MEMORY_BACKEND", "postgres")
    monkeypatch.delenv("LONG_TERM_POSTGRES_DSN", raising=False)

    with pytest.raises(ValueError):
        get_memory_settings()
