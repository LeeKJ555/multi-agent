import logging
from typing import Any

from langgraph.checkpoint.memory import MemorySaver
from langgraph.store.memory import InMemoryStore

from multi_agent_app.config import MemorySettings, get_memory_settings


logger = logging.getLogger(__name__)


def _create_redis_checkpointer(settings: MemorySettings) -> Any:
    if not settings.short_term_redis_url:
        raise ValueError("SHORT_TERM_REDIS_URL is required when SHORT_TERM_MEMORY_BACKEND=redis")

    try:
        from langgraph.checkpoint.redis import RedisSaver
    except ImportError as exc:
        raise RuntimeError(
            "Redis checkpoint backend requires 'langgraph-checkpoint-redis'. "
            "Install it with: pip install langgraph-checkpoint-redis"
        ) from exc

    if hasattr(RedisSaver, "from_conn_string"):
        saver = RedisSaver.from_conn_string(settings.short_term_redis_url)
    else:
        saver = RedisSaver(settings.short_term_redis_url)

    setup = getattr(saver, "setup", None)
    if callable(setup):
        setup()

    return saver


def _fallback_or_raise(exc: Exception, settings: MemorySettings, what: str):
    if settings.fallback_to_inmemory:
        logger.warning("%s init failed (%s). Falling back to in-memory backend.", what, exc)
        return None
    raise exc


def create_memory_store(settings: MemorySettings | None = None) -> InMemoryStore:
    # LangGraph runtime store remains in-memory for this phase. Long-term profiles
    # are handled by profile_repository.py to keep concerns explicit and testable.
    return InMemoryStore()


def create_checkpointer(settings: MemorySettings | None = None):
    settings = settings or get_memory_settings()

    if settings.short_term_backend == "memory":
        return MemorySaver()

    if settings.short_term_backend == "redis":
        try:
            return _create_redis_checkpointer(settings)
        except Exception as exc:
            fallback = _fallback_or_raise(exc, settings, "Redis checkpointer")
            if fallback is None:
                return MemorySaver()

    raise ValueError(f"Unsupported short-term backend: {settings.short_term_backend}")
