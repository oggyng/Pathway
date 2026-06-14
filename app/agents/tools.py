"""LangChain tools that expose the SQLite store to the agent."""
from __future__ import annotations

from langchain.tools import tool

import app.store as store


@tool
def get_profile_tool() -> dict:
    """Return the full user profile including readiness score, skills, milestones, and jobs."""
    profile = store.get_profile(1)
    if not profile:
        return {"error": "Profile not found"}
    return profile.model_dump()


@tool
def get_skills_tool() -> list[dict]:
    """Return the list of skills with current and required proficiency levels (0-10 scale)."""
    profile = store.get_profile(1)
    if not profile:
        return []
    return [s.model_dump() for s in profile.skills]


@tool
def get_roadmap_tool() -> list[dict]:
    """Return the ordered list of career milestones with completion status and due dates."""
    milestones = store.get_roadmap(1)
    return [m.model_dump() for m in milestones]


@tool
def get_job_tool(job_id: int) -> dict:
    """Return a single job opportunity by its ID.

    Args:
        job_id: The numeric ID of the job (1–4 in the current seed data).
    """
    profile = store.get_profile(1)
    if not profile:
        return {"error": "Profile not found"}
    for job in profile.jobs:
        if job.id == job_id:
            return job.model_dump()
    return {"error": f"Job {job_id} not found"}


@tool
def write_roadmap(milestones: list[dict]) -> str:
    """Persist an updated milestone list to the database.

    Args:
        milestones: List of milestone objects. Each must have: id (int),
            title (str), description (str), completed (bool), due_weeks (int|null).
    """
    from app.models import Milestone

    try:
        ms = [Milestone(**m) for m in milestones]
        store.save_roadmap(ms, 1)
        return f"Saved {len(ms)} milestones successfully."
    except Exception as exc:
        return f"Error saving milestones: {exc}"


ALL_TOOLS = [get_profile_tool, get_skills_tool, get_roadmap_tool, get_job_tool, write_roadmap]
