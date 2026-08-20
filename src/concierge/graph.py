"""The Meridian National Customer Service Concierge graph.

A custom LangGraph StateGraph implementing the classic agent loop:

    START -> agent -> (tools? -> agent)* -> END

Exported as `graph` for LangSmith / LangGraph CLI deployment.
"""

from __future__ import annotations

import os
import re

from dotenv import load_dotenv
from langchain_core.messages import SystemMessage, ToolMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import END, START, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

from concierge.context import get_prompt
from concierge.prompts import GROUNDING_POLICY
from concierge.state import ConciergeState
from concierge.tools import TOOLS

load_dotenv(override=True)

# The system prompt (AGENTS.md) is pulled from LangSmith Context Hub at module
# import; a hub edit is picked up on the next process start. Falls back to the
# seed in concierge.prompts.SYSTEM_PROMPT when the hub is unreachable.
SYSTEM_PROMPT = f"{get_prompt()}\n\n{GROUNDING_POLICY}"

_GROUNDED_FACT_PATTERN = re.compile(
    r"\b(?:rate|rates|apr|apy|interest|fee|fees|limit|limits|cutoff|cut[- ]off|"
    r"product terms?|terms?)\b",
    re.IGNORECASE,
)


def _message_role_content(message: object) -> tuple[str | None, object]:
    if isinstance(message, dict):
        return message.get("role"), message.get("content", "")
    return getattr(message, "type", None), getattr(message, "content", "")


def requires_banking_retrieval(messages: list) -> bool:
    """Return whether the latest user question needs banking-document retrieval."""
    for message in reversed(messages):
        role, content = _message_role_content(message)
        if role in {"human", "user"}:
            return bool(
                isinstance(content, str) and _GROUNDED_FACT_PATTERN.search(content)
            )
    return False


def required_retrieval_node(state: ConciergeState) -> dict:
    """Retrieve documentation before answering a factual banking question."""
    query = ""
    for message in reversed(state["messages"]):
        role, content = _message_role_content(message)
        if role in {"human", "user"}:
            query = content
            break
    result = TOOLS[0].invoke({"query": query})
    return {
        "messages": [ToolMessage(content=result, tool_call_id="required-retrieval")],
        "retrieval_calls": state.get("retrieval_calls", 0) + 1,
    }


def _make_model() -> ChatOpenAI:
    model_name = os.getenv("CONCIERGE_MODEL", "gpt-4o-mini")
    base_url = os.getenv("BASE_URL")
    if base_url:
        # Route through the LangSmith LLM Gateway: callers authenticate with
        # their LangSmith API key; provider keys live in Provider Secrets.
        client = ChatOpenAI(
            model=model_name,
            temperature=0.2,
            base_url=base_url,
            api_key=os.environ.get("LANGSMITH_API_KEY_GATEWAY") or os.environ["LANGSMITH_API_KEY"],
        )
    else:
        client = ChatOpenAI(model=model_name, temperature=0.2)
    return client.bind_tools(TOOLS)


def agent_node(state: ConciergeState) -> dict:
    """Call the LLM with the message history plus the system prompt."""
    model = _make_model()
    messages = [SystemMessage(content=SYSTEM_PROMPT), *state["messages"]]
    response = model.invoke(messages)

    retrieval_calls = state.get("retrieval_calls", 0)
    tool_calls = getattr(response, "tool_calls", None) or []
    new_retrievals = sum(
        1 for call in tool_calls if call.get("name") == "search_banking_docs"
    )

    return {
        "messages": [response],
        "retrieval_calls": retrieval_calls + new_retrievals,
    }


def _build_graph():
    builder = StateGraph(ConciergeState)
    builder.add_node("agent", agent_node)
    builder.add_node("required_retrieval", required_retrieval_node)
    builder.add_node("tools", ToolNode(TOOLS, handle_tool_errors=True))

    builder.add_conditional_edges(
        START,
        lambda state: "required_retrieval"
        if requires_banking_retrieval(state["messages"])
        else "agent",
        {"required_retrieval": "required_retrieval", "agent": "agent"},
    )
    builder.add_edge("required_retrieval", "agent")
    builder.add_conditional_edges(
        "agent",
        tools_condition,
        {"tools": "tools", END: END},
    )
    builder.add_edge("tools", "agent")
    return builder.compile()


graph = _build_graph()
