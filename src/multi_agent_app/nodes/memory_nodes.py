import logging
from typing import List

from langchain_core.messages import SystemMessage
from langchain_core.runnables import RunnableConfig
from langgraph.store.base import BaseStore
from pydantic import BaseModel, Field

from multi_agent_app.profile_repository import ProfileRepository
from multi_agent_app.state import State


logger = logging.getLogger(__name__)


class UserProfile(BaseModel):
    customer_id: str = Field(description="The customer ID of the customer")
    music_preferences: List[str] = Field(description="The music preferences of the customer")


def _format_user_memory(user_data) -> str:
    profile = user_data["memory"]
    if hasattr(profile, "music_preferences") and profile.music_preferences:
        return f"Music Preferences: {', '.join(profile.music_preferences)}"
    return ""


def _format_preferences(preferences: list[str] | None) -> str:
    if preferences:
        return f"Music Preferences: {', '.join(preferences)}"
    return ""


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


def load_memory_node(
    state: State,
    config: RunnableConfig,
    store: BaseStore,
    *,
    profile_repository: ProfileRepository | None = None,
):
    user_id = str(state["customer_id"])

    if profile_repository is not None:
        try:
            stored_preferences = profile_repository.get_music_preferences(user_id)
            if stored_preferences is not None:
                return {"loaded_memory": _format_preferences(stored_preferences)}
        except Exception as exc:
            logger.warning("Failed to load long-term profile for user %s: %s", user_id, exc)

    namespace = ("memory_profile", user_id)
    existing_memory = store.get(namespace, "user_memory")
    formatted = ""
    if existing_memory and existing_memory.value:
        formatted = _format_user_memory(existing_memory.value)
    return {"loaded_memory": formatted}


def create_memory_node(llm, profile_repository: ProfileRepository | None = None):
    create_memory_prompt = """
You are an analyst extracting user music preferences from a conversation.
Given conversation and existing profile, return a UserProfile object.
"""

    def _create_memory(state: State, config: RunnableConfig, store: BaseStore):
        user_id = str(state["customer_id"])
        namespace = ("memory_profile", user_id)
        existing = store.get(namespace, "user_memory")

        formatted_memory = ""
        if existing and existing.value:
            profile = existing.value.get("memory")
            formatted_memory = (
                f"Music Preferences: {', '.join(profile.music_preferences or [])}"
            )

        system_msg = SystemMessage(
            content=create_memory_prompt
            + f"\nConversation: {state['messages']}"
            + f"\nExisting profile: {formatted_memory}"
        )

        updated = llm.with_structured_output(
            UserProfile,
            method="function_calling",
        ).invoke([system_msg])

        normalized_preferences = _normalize_preferences(updated.music_preferences or [])

        if profile_repository is not None:
            try:
                profile_repository.upsert_music_preferences(user_id, normalized_preferences)
                persisted_preferences = profile_repository.get_music_preferences(user_id)
                if persisted_preferences is not None:
                    normalized_preferences = _normalize_preferences(persisted_preferences)
            except Exception as exc:
                logger.warning("Failed to write long-term profile for user %s: %s", user_id, exc)

        updated.music_preferences = normalized_preferences
        store.put(namespace, "user_memory", {"memory": updated})
        return {}

    return _create_memory
