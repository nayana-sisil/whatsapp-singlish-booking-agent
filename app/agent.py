from typing import Annotated, TypedDict

from langchain_anthropic import ChatAnthropic
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AnyMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.graph.state import CompiledStateGraph
from langgraph.prebuilt import ToolNode, tools_condition

from app.config import settings
from app.prompts import system_prompt
from app.tools import TOOLS


class AgentState(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]


def _build_llm() -> BaseChatModel:
    if settings.llm_provider == "anthropic":
        return ChatAnthropic(
            model=settings.anthropic_model,
            api_key=settings.anthropic_api_key,
            max_tokens=8192,
            effort=settings.anthropic_effort,
            # On a safety-classifier refusal the API retries on a fallback model instead of returning nothing.
            betas=["server-side-fallback-2026-07-01"],
            model_kwargs={"fallbacks": "default"},
        )
    return ChatGoogleGenerativeAI(model=settings.gemini_model, google_api_key=settings.google_api_key)


def build_graph(checkpointer: BaseCheckpointSaver) -> CompiledStateGraph:
    llm = _build_llm().bind_tools(TOOLS)

    async def call_model(state: AgentState) -> dict:
        response = await llm.ainvoke([SystemMessage(system_prompt()), *state["messages"]])
        return {"messages": [response]}

    builder = StateGraph(AgentState)
    builder.add_node("agent", call_model)
    # handle_tool_errors returns bad-argument errors (e.g. a malformed date) to the model so it can retry.
    builder.add_node("tools", ToolNode(TOOLS, handle_tool_errors=True))
    builder.add_edge(START, "agent")
    builder.add_conditional_edges("agent", tools_condition)
    builder.add_edge("tools", "agent")
    return builder.compile(checkpointer=checkpointer)


async def reply(
    graph: CompiledStateGraph, thread_id: str, customer_phone: str, text: str
) -> tuple[str, list[ToolMessage]]:
    """Run one customer turn; returns the reply text and the tool results produced during this turn."""
    result = await graph.ainvoke(
        {"messages": [HumanMessage(text)]},
        {"configurable": {"thread_id": thread_id, "customer_phone": customer_phone}},
    )
    messages = result["messages"]
    turn_start = max(i for i, m in enumerate(messages) if isinstance(m, HumanMessage))
    tool_results = [m for m in messages[turn_start:] if isinstance(m, ToolMessage)]
    return messages[-1].text, tool_results
