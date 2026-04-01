from langchain_core.messages import SystemMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph
from langgraph.prebuilt import ToolNode

from multi_agent_app.state import State


def generate_music_assistant_prompt(memory: str = "None") -> str:
    return f"""
    You are a member of the assistant team, focused on music catalog support.

    Prior saved user preferences: {memory}

    Use tools when needed to search songs, artists, albums, and genres.
    """


def build_music_subagent(llm, music_tools, checkpointer, store):
    llm_with_music_tools = llm.bind_tools(music_tools)
    music_tool_node = ToolNode(music_tools)

    def music_assistant(state: State, config: RunnableConfig):
        memory = state.get("loaded_memory", "None")
        prompt = generate_music_assistant_prompt(memory)
        response = llm_with_music_tools.invoke([SystemMessage(prompt)] + state["messages"])
        return {"messages": [response]}

    def should_continue(state: State, config: RunnableConfig):
        if not state["messages"][-1].tool_calls:
            return "end"
        return "continue"

    workflow = StateGraph(State)
    workflow.add_node("music_assistant", music_assistant)
    workflow.add_node("music_tool_node", music_tool_node)
    workflow.add_edge(START, "music_assistant")
    workflow.add_conditional_edges(
        "music_assistant",
        should_continue,
        {"continue": "music_tool_node", "end": END},
    )
    workflow.add_edge("music_tool_node", "music_assistant")

    return workflow.compile(
        name="music_catalog_subagent",
        checkpointer=checkpointer,
        store=store,
    )
