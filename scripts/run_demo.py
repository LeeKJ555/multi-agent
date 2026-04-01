import asyncio
import uuid

from langchain_core.messages import HumanMessage
from langgraph.types import Command

from multi_agent_app.graph_factory import build_final_graph


async def main():
    graph = build_final_graph()

    thread_id = uuid.uuid4()
    cfg = {"configurable": {"thread_id": thread_id, "user_id": "10"}}

    question = "How much was my most recent purchase?"
    result = await graph.ainvoke({"messages": [HumanMessage(content=question)]}, config=cfg)

    print("First pass:")
    for m in result["messages"]:
        print(getattr(m, "content", m))

    result = await graph.ainvoke(Command(resume="My customer ID is 10"), config=cfg)

    print("\nAfter resume:")
    for m in result["messages"]:
        print(getattr(m, "content", m))


if __name__ == "__main__":
    asyncio.run(main())
