from __future__ import annotations
from typing import Annotated, Any
from typing_extensions import TypedDict

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages


class AgentState(TypedDict):
    # Append-only message list managed by LangGraph's reducer.
    messages: Annotated[list[BaseMessage], add_messages]

    # Snapshot of the active user profile (populated at graph entry).
    profile: dict[str, Any] | None

    # How many reasoning steps the graph has taken in this run.
    step_count: int

    # Structured payloads the frontend renders as cards (skill gaps,
    # milestone progress, job matches, etc.).
    cards: list[dict[str, Any]]
