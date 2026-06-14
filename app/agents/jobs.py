"""job_analyst — computes match %, explains fit, identifies gaps, drafts cover letters."""
from functools import lru_cache

from langchain.tools import tool
from langgraph.prebuilt import create_react_agent
from langgraph.graph.state import CompiledStateGraph

from app.llm import get_llm
from app.agents.tools import get_profile_tool, get_job_tool
import app.store as store

name = "job_analyst"
description = (
    "Given a job ID, retrieves the posting and the user's profile, explains "
    "why they match (strengths), surfaces skill gaps, and drafts a tailored "
    "cover letter."
)


# ── Local tool ────────────────────────────────────────────────────────────────

@tool
def compute_match(job_id: int) -> dict:
    """Compute skill alignment between the user's profile and a specific job.

    Returns match_pct, readiness, a list of strengths (skills at or above
    required level), and a prioritised list of gaps (skills below required
    level, sorted by gap size descending).

    Args:
        job_id: The numeric ID of the job to analyse.
    """
    profile = store.get_profile(1)
    if not profile:
        return {"error": "Profile not found"}

    job = next((j for j in profile.jobs if j.id == job_id), None)
    if not job:
        return {"error": f"Job {job_id} not found"}

    strengths = [
        s.model_dump()
        for s in profile.skills
        if s.current_level >= s.required_level
    ]
    gaps = sorted(
        [
            {
                "name": s.name,
                "current_level": s.current_level,
                "required_level": s.required_level,
                "gap": s.required_level - s.current_level,
            }
            for s in profile.skills
            if s.current_level < s.required_level
        ],
        key=lambda x: x["gap"],
        reverse=True,
    )

    return {
        "job": job.model_dump(),
        "match_pct": job.match_pct,
        "profile_readiness": profile.readiness,
        "target_role": profile.target_role,
        "strengths": strengths,
        "gaps": gaps,
    }


# ── Agent ─────────────────────────────────────────────────────────────────────

_PROMPT = """\
You are a job match analyst and cover letter writer inside PathwayAI.

Workflow (always follow this order):
1. Call get_profile_tool to load the user's full profile.
2. Call get_job_tool with the job_id to get the posting details.
3. Call compute_match with the same job_id for a quantified skill alignment.
4. Synthesise a response with four clearly labelled sections:

   ## Match Summary
   One sentence with the match percentage and headline reason.

   ## Why You Match
   3-5 bullet points citing specific skills/milestones that align with the role.

   ## Skill Gaps to Address
   Bullet list of gaps from compute_match, ordered by priority. For each gap,
   suggest one concrete action to close it (course, project, cert).

   ## Cover Letter Draft
   Three short paragraphs (~60 words each):
   - Para 1: Hook — why this company and role excite the user.
   - Para 2: Evidence — two specific achievements or projects.
   - Para 3: Forward-looking close with a clear call to action.

Be honest about gaps; do not oversell. Use the user's actual name from the profile.
"""


@lru_cache(maxsize=1)
def build() -> CompiledStateGraph:
    return create_react_agent(
        model=get_llm(),
        tools=[get_profile_tool, get_job_tool, compute_match],
        prompt=_PROMPT,
        name=name,
    )
