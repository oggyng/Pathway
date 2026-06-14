"""Supervisor orchestrator — routes messages to specialist agents.

Uses langgraph-supervisor 0.0.31 / langgraph 1.x.
create_supervisor() returns an uncompiled StateGraph; we compile it here.
"""
from __future__ import annotations

import json
from functools import lru_cache
from typing import Annotated, Any

from langchain_core.messages import AIMessage, BaseMessage, RemoveMessage, SystemMessage
from langgraph.graph.message import REMOVE_ALL_MESSAGES, add_messages
from langgraph.managed.is_last_step import RemainingStepsManager
from langgraph_supervisor import create_supervisor
from typing_extensions import NotRequired, TypedDict

from app.llm import get_llm
from app.store import get_profile as _load_profile

import app.agents.coach as coach_mod
import app.agents.jobs as jobs_mod
import app.agents.resume as resume_mod
import app.agents.roadmap as roadmap_mod

# ── Whitelist ─────────────────────────────────────────────────────────────────

VALID_AGENTS: frozenset[str] = frozenset(
    {coach_mod.name, roadmap_mod.name, resume_mod.name, jobs_mod.name}
)
_VALID_TOOLS: frozenset[str] = frozenset(f"transfer_to_{n}" for n in VALID_AGENTS)


# ── State ─────────────────────────────────────────────────────────────────────
# remaining_steps is required by create_react_agent (managed by RemainingStepsManager).
# All other custom fields are NotRequired so callers can omit them.

class OrchestratorState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
    remaining_steps: NotRequired[Annotated[int, RemainingStepsManager]]
    profile: NotRequired[dict[str, Any] | None]
    step_count: NotRequired[int]
    cards: NotRequired[list[dict[str, Any]]]


# ── Supervisor prompt ─────────────────────────────────────────────────────────

_PROMPT = (
    "You are the routing supervisor for PathwayAI. "
    "Your ONLY job is to hand the conversation to the right specialist — "
    "never answer the user directly.\n\n"
    "Specialists:\n"
    f"• {coach_mod.name}: {coach_mod.description}\n"
    f"• {roadmap_mod.name}: {roadmap_mod.description}\n"
    f"• {resume_mod.name}: {resume_mod.description}\n"
    f"• {jobs_mod.name}: {jobs_mod.description}\n\n"
    "Rules:\n"
    "1. Pick exactly ONE specialist per user turn.\n"
    "2. Do not add commentary after the specialist responds — return it as-is.\n"
    "3. If the question mentions jobs AND roadmap, prefer job_analyst.\n"
    "4. Questions about Docker, certifications, milestones, or skill planning "
    "→ roadmap_planner.\n"
    "5. Questions about readiness, motivation, next steps → career_coach.\n"
)


# ── Hooks ─────────────────────────────────────────────────────────────────────

def _inject_profile(state: OrchestratorState) -> dict:
    """Pre-model hook: prepend a live profile snapshot to the LLM input.

    Uses llm_input_messages so the snapshot is visible to the LLM each turn
    without being persisted into state['messages'].
    """
    profile = _load_profile(1)
    base = list(state["messages"])

    if not profile:
        return {"llm_input_messages": base}

    next_ms = next(
        (m.title for m in profile.milestones if not m.completed), "all done"
    )
    top_gaps = [
        s.name
        for s in sorted(
            profile.skills,
            key=lambda s: s.required_level - s.current_level,
            reverse=True,
        )
        if s.current_level < s.required_level
    ][:3]

    ctx = SystemMessage(
        content=(
            f"[Live context] User: {profile.name} | Target: {profile.target_role} | "
            f"Readiness: {profile.readiness}/100 | "
            f"Next milestone: {next_ms} | "
            f"Top gaps: {', '.join(top_gaps) or 'none'}"
        )
    )
    return {
        "profile": profile.model_dump(),
        "llm_input_messages": [ctx] + base,
    }


def _circuit_breaker(state: OrchestratorState) -> dict:
    """Post-model hook: increment step_count; hard-stop at 6 or on bad routes.

    If the supervisor LLM tried to route to an unrecognised agent, or if we've
    hit the step limit, we strip the tool-call from the last AIMessage so
    tools_condition routes to END instead of executing the handoff.
    """
    step = state.get("step_count", 0) + 1
    updates: dict[str, Any] = {"step_count": step}

    msgs = list(state.get("messages", []))
    last_ai = next((m for m in reversed(msgs) if isinstance(m, AIMessage)), None)
    if last_ai is None:
        return updates

    tool_calls: list[dict] = getattr(last_ai, "tool_calls", []) or []
    invalid = [tc for tc in tool_calls if tc["name"] not in _VALID_TOOLS]

    if step >= 6 or invalid:
        reason = (
            "Step limit (6) reached."
            if step >= 6
            else f"Unrecognised route: {[tc['name'] for tc in invalid]}"
        )
        # Replace the tool-calling AIMessage with a plain one so the graph ends.
        updates["messages"] = [
            RemoveMessage(id=last_ai.id),
            AIMessage(
                content=f"[PathwayAI] {reason} Returning best available response."
            ),
        ]

    return updates


# ── Builder ───────────────────────────────────────────────────────────────────

@lru_cache(maxsize=1)
def build():
    """Return the compiled orchestrator graph (singleton)."""
    specialists = [
        coach_mod.build(),
        roadmap_mod.build(),
        resume_mod.build(),
        jobs_mod.build(),
    ]
    # create_supervisor returns an uncompiled StateGraph in 0.0.31 — compile here.
    builder = create_supervisor(
        agents=specialists,
        model=get_llm(),
        prompt=_PROMPT,
        state_schema=OrchestratorState,
        pre_model_hook=_inject_profile,
        post_model_hook=_circuit_breaker,
        output_mode="last_message",
        add_handoff_messages=False,  # keep message list clean for the frontend
    )
    return builder.compile()


# ── Helpers ───────────────────────────────────────────────────────────────────

def extract_reply(state: dict[str, Any]) -> str:
    """Return the last AI message content from final orchestrator state."""
    for msg in reversed(state.get("messages", [])):
        if isinstance(msg, AIMessage) and msg.content:
            return str(msg.content)
    return "I was unable to generate a response. Please try again."


def extract_cards(state: dict[str, Any]) -> list[dict[str, Any]]:
    """Pull structured card payloads from the final state.

    Specialist agents that produce structured_response (roadmap_planner,
    resume_reviewer) may embed JSON in their final message. We surface those
    as cards so the frontend can render rich UI without parsing prose.
    """
    cards: list[dict[str, Any]] = list(state.get("cards", []))

    for msg in reversed(state.get("messages", [])):
        if not isinstance(msg, AIMessage):
            continue
        content = msg.content
        if isinstance(content, str) and content.strip().startswith("{"):
            try:
                payload = json.loads(content)
                if isinstance(payload, dict) and any(
                    k in payload
                    for k in ("milestones", "score", "match_pct", "summary", "issues")
                ):
                    cards.append(payload)
            except json.JSONDecodeError:
                pass
        break  # only inspect the most recent AI message

    return cards
