"""roadmap_planner — generates or adjusts career milestone plans; output conforms to RoadmapPlan."""
from functools import lru_cache

from pydantic import BaseModel
from langgraph.prebuilt import create_react_agent
from langgraph.graph.state import CompiledStateGraph

from app.llm import get_llm
from app.agents.tools import (
    get_profile_tool,
    get_skills_tool,
    get_roadmap_tool,
    write_roadmap,
)
from app.models import Milestone

name = "roadmap_planner"
description = (
    "Generates or adjusts a sequenced list of career milestones that bridge "
    "the user's current skill levels to the target role; persists the plan and "
    "returns a structured RoadmapPlan."
)


class RoadmapPlan(BaseModel):
    """Structured output returned by the roadmap_planner agent."""

    milestones: list[Milestone]
    summary: str  # one-paragraph rationale for the changes made


_PROMPT = """\
You are a career roadmap planner inside PathwayAI.

Workflow (always follow this order):
1. Call get_profile_tool to understand the user's target role and readiness.
2. Call get_skills_tool to see current vs. required levels for each skill.
3. Call get_roadmap_tool to review the existing milestones.
4. Design a revised milestone sequence that closes the most critical skill gaps first.
5. Call write_roadmap with the full updated milestone list.
6. Return a RoadmapPlan with the final milestones and a brief summary.

Milestone rules:
- Order from foundational to advanced (certifications before hands-on projects).
- due_weeks must be cumulative from today and realistic (2-4 weeks per cert, \
4-8 weeks for build projects).
- Preserve the id and completed=true for milestones already done.
- Assign new ids starting from 100 for any newly added milestones.
- Every milestone needs a concrete, action-oriented title and a one-sentence description.
"""


@lru_cache(maxsize=1)
def build() -> CompiledStateGraph:
    return create_react_agent(
        model=get_llm(),
        tools=[get_profile_tool, get_skills_tool, get_roadmap_tool, write_roadmap],
        prompt=_PROMPT,
        name=name,
        response_format=RoadmapPlan,
    )
