from langgraph_supervisor import create_supervisor

from multi_agent_app.state import State


SUPERVISOR_PROMPT = """
You are a supervisor for a digital music store support team.
Route user queries to one of two sub-agents:
- music catalog sub-agent
- invoice information sub-agent
"""


def build_supervisor(llm, music_subagent, invoice_subagent, checkpointer, store):
    workflow = create_supervisor(
        agents=[invoice_subagent, music_subagent],
        output_mode="last_message",
        model=llm,
        prompt=SUPERVISOR_PROMPT,
        state_schema=State,
    )
    return workflow.compile(
        name="supervisor",
        checkpointer=checkpointer,
        store=store,
    )
