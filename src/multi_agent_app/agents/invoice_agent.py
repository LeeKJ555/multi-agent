from langgraph.prebuilt import create_react_agent

from multi_agent_app.state import State


INVOICE_PROMPT = """
You are a sub-agent specialized in invoice information retrieval.
Use invoice tools to answer invoice-related questions accurately.
"""


def build_invoice_subagent(llm, invoice_tools, checkpointer, store):
    return create_react_agent(
        llm,
        tools=invoice_tools,
        name="invoice_information_subagent",
        prompt=INVOICE_PROMPT,
        state_schema=State,
        checkpointer=checkpointer,
        store=store,
    )
