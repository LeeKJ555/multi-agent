import uuid

from langchain_core.messages import HumanMessage
from langsmith import Client

from multi_agent_app.agents import (
    build_invoice_subagent,
    build_music_subagent,
    build_supervisor,
)
from multi_agent_app.config import get_llm
from multi_agent_app.db import get_db
from multi_agent_app.evals.datasets import ensure_dataset
from multi_agent_app.memory import create_checkpointer, create_memory_store
from multi_agent_app.tools import get_invoice_tools, get_music_tools


async def run_single_step_eval():
    llm = get_llm()
    db = get_db()
    checkpointer = create_checkpointer()
    store = create_memory_store()

    music_subagent = build_music_subagent(llm, get_music_tools(db), checkpointer, store)
    invoice_subagent = build_invoice_subagent(
        llm,
        get_invoice_tools(db),
        checkpointer,
        store,
    )
    supervisor = build_supervisor(
        llm,
        music_subagent,
        invoice_subagent,
        checkpointer,
        store,
    )

    client = Client()

    examples = [
        {
            "messages": "My customer ID is 1. What's my most recent purchase?",
            "route": "transfer_to_invoice_information_subagent",
        },
        {
            "messages": "What songs do you have by U2?",
            "route": "transfer_to_music_catalog_subagent",
        },
    ]
    dataset_name = "Multi-Agent Split: Single Step"
    ensure_dataset(client, dataset_name, examples, "messages", "route")

    async def run_supervisor_routing(inputs: dict):
        result = await supervisor.ainvoke(
            {"messages": [HumanMessage(content=inputs["messages"])]},
            interrupt_before=["music_catalog_subagent", "invoice_information_subagent"],
            config={"configurable": {"thread_id": uuid.uuid4(), "user_id": "10"}},
        )
        return {"route": result["messages"][-1].name}

    def correct(outputs: dict, reference_outputs: dict) -> bool:
        return outputs["route"] == reference_outputs["route"]

    return await client.aevaluate(
        run_supervisor_routing,
        data=dataset_name,
        evaluators=[correct],
        experiment_prefix="multi-agent-single-step",
        max_concurrency=3,
    )
