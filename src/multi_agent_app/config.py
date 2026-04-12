import os
from dataclasses import dataclass
from typing import Literal

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI


def init_env() -> None:
    load_dotenv(dotenv_path=".env", override=True)


def get_llm(model_name: str = "deepseek-chat", temperature: float = 0.0) -> ChatOpenAI:
    init_env()
    return ChatOpenAI(model_name=model_name, temperature=temperature)


def _get_bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _sanitize_table_name(name: str) -> str:
    if not name:
        raise ValueError("LONG_TERM_MEMORY_TABLE must not be empty")
    allowed = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_")
    if any(ch not in allowed for ch in name):
        raise ValueError("LONG_TERM_MEMORY_TABLE can only contain letters, numbers and underscore")
    return name


@dataclass(frozen=True)
class MemorySettings:
    short_term_backend: Literal["memory", "redis"]
    short_term_redis_url: str | None
    short_term_redis_ttl_seconds: int
    long_term_backend: Literal["memory", "postgres"]
    long_term_postgres_dsn: str | None
    long_term_table: str
    long_term_auto_create_table: bool
    fallback_to_inmemory: bool


def get_memory_settings() -> MemorySettings:
    init_env()

    short_term_backend = os.getenv("SHORT_TERM_MEMORY_BACKEND", "memory").strip().lower()
    if short_term_backend not in {"memory", "redis"}:
        raise ValueError("SHORT_TERM_MEMORY_BACKEND must be one of: memory, redis")

    long_term_backend = os.getenv("LONG_TERM_MEMORY_BACKEND", "memory").strip().lower()
    if long_term_backend not in {"memory", "postgres"}:
        raise ValueError("LONG_TERM_MEMORY_BACKEND must be one of: memory, postgres")

    redis_url = os.getenv("SHORT_TERM_REDIS_URL")
    if short_term_backend == "redis" and not redis_url:
        raise ValueError("SHORT_TERM_REDIS_URL is required when SHORT_TERM_MEMORY_BACKEND=redis")

    postgres_dsn = os.getenv("LONG_TERM_POSTGRES_DSN")
    if long_term_backend == "postgres" and not postgres_dsn:
        raise ValueError(
            "LONG_TERM_POSTGRES_DSN is required when LONG_TERM_MEMORY_BACKEND=postgres"
        )

    redis_ttl = int(os.getenv("SHORT_TERM_REDIS_TTL_SECONDS", "3600"))
    if redis_ttl <= 0:
        raise ValueError("SHORT_TERM_REDIS_TTL_SECONDS must be > 0")

    table_name = _sanitize_table_name(
        os.getenv("LONG_TERM_MEMORY_TABLE", "user_memory_profiles").strip()
    )

    return MemorySettings(
        short_term_backend=short_term_backend,
        short_term_redis_url=redis_url,
        short_term_redis_ttl_seconds=redis_ttl,
        long_term_backend=long_term_backend,
        long_term_postgres_dsn=postgres_dsn,
        long_term_table=table_name,
        long_term_auto_create_table=_get_bool("LONG_TERM_AUTO_CREATE_TABLE", True),
        fallback_to_inmemory=_get_bool("MEMORY_FALLBACK_TO_INMEMORY", True),
    )
