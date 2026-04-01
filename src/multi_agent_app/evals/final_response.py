import uuid

from langgraph.types import Command
from langsmith import Client
from openevals.llm import create_llm_as_judge
from openevals.prompts import CORRECTNESS_PROMPT
from typing_extensions import Annotated, TypedDict

from multi_agent_app.config import get_llm
from multi_agent_app.evals.datasets import ensure_dataset
from multi_agent_app.graph_factory import build_final_graph


async def run_final_response_eval():
    llm = get_llm()
    graph = build_final_graph()
    client = Client()

    examples = [
        {
            "question": "My name is Aaron Mitchell. My number associated with my account is +1 (204) 452-6452. I am trying to find the invoice number for my most recent song purchase. Could you help me with it?",
            "response": "The Invoice ID of your most recent purchase was 342.",
        },
        {
            "question": "What albums do you have by Coldplay?",
            "response": "There are no Coldplay albums available in our catalog at the moment.",
        },
    ]

    dataset_name = "Multi-Agent Split: Final Response"
    ensure_dataset(client, dataset_name, examples, "question", "response")

    async def run_graph(inputs: dict):
        thread_id = uuid.uuid4()
        cfg = {"configurable": {"thread_id": thread_id, "user_id": "10"}}
        await graph.ainvoke(
            {"messages": [{"role": "user", "content": inputs["question"]}]},
            config=cfg,
        )
        result = await graph.ainvoke(Command(resume="My customer ID is 10"), config=cfg)
        return {"response": result["messages"][-1].content}

    correctness_evaluator = create_llm_as_judge(
        prompt=CORRECTNESS_PROMPT,
        feedback_key="correctness",
        judge=llm,
    )

    grader_instructions = """You are a teacher grading a quiz.
Grade factual accuracy of STUDENT RESPONSE against GROUND TRUTH RESPONSE."""

    class Grade(TypedDict):
        reasoning: Annotated[str, ..., "Reasoning for the grade"]
        is_correct: Annotated[bool, ..., "True if the response is correct"]

    grader_llm = llm.with_structured_output(Grade, method="function_calling")

    async def final_answer_correct(inputs: dict, outputs: dict, reference_outputs: dict) -> bool:
        user = (
            f"QUESTION: {inputs['question']}\n"
            f"GROUND TRUTH RESPONSE: {reference_outputs['response']}\n"
            f"STUDENT RESPONSE: {outputs['response']}"
        )
        grade = await grader_llm.ainvoke(
            [
                {"role": "system", "content": grader_instructions},
                {"role": "user", "content": user},
            ]
        )
        return grade["is_correct"]

    return await client.aevaluate(
        run_graph,
        data=dataset_name,
        evaluators=[final_answer_correct, correctness_evaluator],
        experiment_prefix="multi-agent-final",
        num_repetitions=1,
        max_concurrency=3,
    )
