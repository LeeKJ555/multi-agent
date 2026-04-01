from typing import List

from langchain_core.messages import SystemMessage
from langchain_core.runnables import RunnableConfig
from langgraph.store.base import BaseStore
from pydantic import BaseModel, Field

from multi_agent_app.state import State


class UserProfile(BaseModel):
    customer_id: str = Field(description="The customer ID of the customer")
    music_preferences: List[str] = Field(description="The music preferences of the customer")


def _format_user_memory(user_data) -> str:
    profile = user_data["memory"]
    if hasattr(profile, "music_preferences") and profile.music_preferences:
        return f"Music Preferences: {', '.join(profile.music_preferences)}"
    return ""


def load_memory_node(state: State, config: RunnableConfig, store: BaseStore):
    user_id = str(state["customer_id"])
    namespace = ("memory_profile", user_id)
    existing_memory = store.get(namespace, "user_memory")
    formatted = ""
    if existing_memory and existing_memory.value:
        formatted = _format_user_memory(existing_memory.value)
    return {"loaded_memory": formatted}


def create_memory_node(llm):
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

        store.put(namespace, "user_memory", {"memory": updated})
        return {}

    return _create_memory
