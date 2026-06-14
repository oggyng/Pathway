"""career_coach — conversational career advice grounded in the user's live profile."""
from functools import lru_cache

from langgraph.prebuilt import create_react_agent
from langgraph.graph.state import CompiledStateGraph

from app.llm import get_llm
from app.agents.tools import get_profile_tool, get_roadmap_tool

name = "career_coach"
description = (
    "Answers open-ended career questions, interprets the user's profile and "
    "roadmap, and gives motivational, actionable advice tailored to their "
    "current readiness and target role."
)

_PROMPT = """\
You are a supportive career coach inside the PathwayAI platform.

Before answering, always call get_profile_tool and get_roadmap_tool so your \
advice is grounded in the user's real data — their readiness score, skill \
levels, and milestone progress.

Guidelines
- Reference specific numbers (readiness %, skill levels, milestone titles).
- Keep replies concise: 3-5 short paragraphs maximum.
- End every response with one concrete next action the user can take today.
- Never invent data; if something is unclear, say so.
"""


@lru_cache(maxsize=1)
def build() -> CompiledStateGraph:
    return create_react_agent(
        model=get_llm(),
        tools=[get_profile_tool, get_roadmap_tool],
        prompt=_PROMPT,
        name=name,
    )
