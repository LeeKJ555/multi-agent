from langgraph.graph import END, START, StateGraph

from multi_agent_app.agents import (
    build_invoice_subagent,
    build_music_subagent,
    build_supervisor,
)
from multi_agent_app.config import get_llm
from multi_agent_app.db import get_db
from multi_agent_app.memory import create_checkpointer, create_memory_store
from multi_agent_app.nodes import (
    create_memory_node,
    human_input_node,
    load_memory_node,
    should_interrupt,
    verify_info_node,
)
from multi_agent_app.state import State
from multi_agent_app.tools import get_invoice_tools, get_music_tools


def build_final_graph():
    llm = get_llm()
    db = get_db()
    checkpointer = create_checkpointer()
    store = create_memory_store()

    music_tools = get_music_tools(db)
    invoice_tools = get_invoice_tools(db)

    music_subagent = build_music_subagent(llm, music_tools, checkpointer, store)
    invoice_subagent = build_invoice_subagent(llm, invoice_tools, checkpointer, store)
    supervisor = build_supervisor(
        llm,
        music_subagent,
        invoice_subagent,
        checkpointer,
        store,
    )

    verify_node = verify_info_node(llm, db)
    create_mem_node = create_memory_node(llm)

    workflow = StateGraph(State)
    workflow.add_node("verify_info", verify_node)
    workflow.add_node("human_input", human_input_node)
    workflow.add_node("load_memory", load_memory_node)
    workflow.add_node("supervisor", supervisor)
    workflow.add_node("create_memory", create_mem_node)

    workflow.add_edge(START, "verify_info")
    workflow.add_conditional_edges(
        "verify_info",
        should_interrupt,
        {"continue": "load_memory", "interrupt": "human_input"},
    )
    workflow.add_edge("human_input", "verify_info")
    workflow.add_edge("load_memory", "supervisor")
    workflow.add_edge("supervisor", "create_memory")
    workflow.add_edge("create_memory", END)

    graph = workflow.compile(
        name="multi_agent_graph",
        checkpointer=checkpointer,
        store=store,
    )

    return graph
