from langgraph.checkpoint.memory import MemorySaver
from langgraph.store.memory import InMemoryStore


def create_memory_store() -> InMemoryStore:
    return InMemoryStore()


def create_checkpointer() -> MemorySaver:
    return MemorySaver()
