import ast
from typing import Optional

from langchain_core.messages import SystemMessage
from langchain_core.runnables import RunnableConfig
from langgraph.types import interrupt
from pydantic import BaseModel, Field

from multi_agent_app.state import State


class UserInput(BaseModel):
    identifier: str = Field(
        description="Identifier, which can be a customer ID, email, or phone number."
    )


def get_customer_id_from_identifier(db, identifier: str) -> Optional[int]:
    if not identifier:
        return None
    if identifier.isdigit():
        return int(identifier)
    if identifier.startswith("+"):
        result = db.run(f"SELECT CustomerId FROM Customer WHERE Phone = '{identifier}';")
        parsed = ast.literal_eval(result)
        return parsed[0][0] if parsed else None
    if "@" in identifier:
        result = db.run(f"SELECT CustomerId FROM Customer WHERE Email = '{identifier}';")
        parsed = ast.literal_eval(result)
        return parsed[0][0] if parsed else None
    return None


def verify_info_node(llm, db):
    structured_llm = llm.with_structured_output(schema=UserInput, method="function_calling")
    structured_prompt = (
        "You are responsible for extracting customer identifier from the latest message."
    )

    def _verify_info(state: State, config: RunnableConfig):
        if state.get("customer_id") is not None:
            return {}

        parsed = structured_llm.invoke(
            [SystemMessage(content=structured_prompt), state["messages"][-1]]
        )
        customer_id = get_customer_id_from_identifier(db, parsed.identifier)

        if customer_id is not None:
            return {
                "customer_id": customer_id,
                "messages": [
                    SystemMessage(
                        content=(
                            "Thank you for providing your information. "
                            f"I verified your account with customer id {customer_id}."
                        )
                    )
                ],
            }

        response = llm.invoke(
            [
                SystemMessage(
                    content=(
                        "Please provide your customer identifier "
                        "(customer ID, email, or phone number)."
                    )
                )
            ]
            + state["messages"]
        )
        return {"messages": [response]}

    return _verify_info


def human_input_node(state: State, config: RunnableConfig):
    user_input = interrupt("Please provide input.")
    return {"messages": [user_input]}


def should_interrupt(state: State, config: RunnableConfig):
    if state.get("customer_id") is not None:
        return "continue"
    return "interrupt"
