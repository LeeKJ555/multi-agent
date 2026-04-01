import uuid

from langgraph.types import Command
from langsmith import Client

from multi_agent_app.evals.datasets import ensure_dataset
from multi_agent_app.graph_factory import build_final_graph


async def run_trajectory_eval():
    graph = build_final_graph()
    client = Client()

    examples = [
        {
            "question": "My customer ID is 1. What's my most recent purchase?",
            "trajectory": ["verify_info", "load_memory", "supervisor", "create_memory"],
        },
        {
            "question": "What songs do you have by U2?",
            "trajectory": [
                "verify_info",
                "human_input",
                "verify_info",
                "load_memory",
                "supervisor",
                "create_memory",
            ],
        },
    ]
    dataset_name = "Multi-Agent Split: Trajectory"
    ensure_dataset(client, dataset_name, examples, "question", "trajectory")

    async def run_graph(inputs: dict):
        trajectory = []
        thread_id = uuid.uuid4()
        cfg = {"configurable": {"thread_id": thread_id, "user_id": "10"}}

        async for chunk in graph.astream(
            {"messages": [{"role": "user", "content": inputs["question"]}]},
            config=cfg,
            stream_mode="debug",
        ):
            if chunk["type"] == "task":
                trajectory.append(chunk["payload"]["name"])

        async for chunk in graph.astream(
            Command(resume="My customer ID is 10"),
            config=cfg,
            stream_mode="debug",
        ):
            if chunk["type"] == "task":
                trajectory.append(chunk["payload"]["name"])

        return {"trajectory": trajectory}

    def evaluate_exact_match(outputs: dict, reference_outputs: dict):
        return {
            "key": "exact_match",
            "score": outputs["trajectory"] == reference_outputs["trajectory"],
        }

    def evaluate_extra_steps(outputs: dict, reference_outputs: dict):
        i = j = 0
        unmatched_steps = 0

        while i < len(reference_outputs["trajectory"]) and j < len(outputs["trajectory"]):
            if reference_outputs["trajectory"][i] == outputs["trajectory"][j]:
                i += 1
            else:
                unmatched_steps += 1
            j += 1

        unmatched_steps += len(outputs["trajectory"]) - j
        return {"key": "unmatched_steps", "score": unmatched_steps}

    return await client.aevaluate(
        run_graph,
        data=dataset_name,
        evaluators=[evaluate_extra_steps, evaluate_exact_match],
        experiment_prefix="multi-agent-trajectory",
        num_repetitions=1,
        max_concurrency=3,
    )
