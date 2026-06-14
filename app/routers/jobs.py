"""POST /api/jobs/match        — computed skill alignment (no LLM)
POST /api/jobs/cover-letter  — AI-drafted cover letter via jobs agent
"""
from __future__ import annotations
import re

from fastapi import APIRouter, HTTPException
from langchain_core.messages import AIMessage, HumanMessage

import app.agents.jobs as jobs_mod
import app.store as store
from app.models import (
    CoverLetterRequest,
    CoverLetterResponse,
    GapSkill,
    JobMatchRequest,
    JobMatchResponse,
    MatchSkill,
)

router = APIRouter(prefix="/api/jobs", tags=["jobs"])

# ── Helpers ───────────────────────────────────────────────────────────────────

# Map 0-10 internal levels to the 5-level names the frontend uses
_LEVEL_NAMES = ["None", "Beginner", "Intermediate", "Proficient", "Expert"]


def _level_name(raw: int) -> str:
    """Convert 0-10 internal level to frontend label (0-4 scale labels)."""
    idx = round(raw / 10 * 4)
    return _LEVEL_NAMES[min(idx, 4)]


def _next_milestone_for_skill(skill_name: str) -> str:
    milestones = store.get_roadmap(1)
    low = skill_name.lower()
    for ms in milestones:
        if not ms.completed and low in ms.title.lower():
            return f"Covered in milestone: {ms.title} (due Wk {ms.due_weeks})"
    return ""


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.post("/match", response_model=JobMatchResponse)
def match(req: JobMatchRequest) -> JobMatchResponse:
    profile = store.get_profile(1)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")

    job = next((j for j in profile.jobs if j.id == req.job_id), None)
    if not job:
        raise HTTPException(status_code=404, detail=f"Job {req.job_id} not found")

    strengths = [s for s in profile.skills if s.current_level >= s.required_level]
    gaps_raw = sorted(
        [s for s in profile.skills if s.current_level < s.required_level],
        key=lambda s: s.required_level - s.current_level,
        reverse=True,
    )

    match_skills = [
        MatchSkill(
            skill=s.name,
            your_level=_level_name(s.current_level),
            required_level=_level_name(s.required_level),
        )
        for s in strengths
    ]

    gap_skills = [
        GapSkill(
            skill=s.name,
            status=f"{_level_name(s.current_level)} → need {_level_name(s.required_level)}",
            note=_next_milestone_for_skill(s.name),
        )
        for s in gaps_raw
    ]

    why = [
        f"{s.name}: currently {_level_name(s.current_level)}, meets the {_level_name(s.required_level)} bar"
        for s in strengths[:4]
    ]

    return JobMatchResponse(
        job_id=job.id,
        company=job.company,
        role=job.role,
        match_pct=job.match_pct,
        match_skills=match_skills,
        gap_skills=gap_skills,
        why_you_match=why,
        apply_threshold=80,
    )


@router.post("/cover-letter", response_model=CoverLetterResponse)
async def cover_letter(req: CoverLetterRequest) -> CoverLetterResponse:
    profile = store.get_profile(1)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")

    job = next((j for j in profile.jobs if j.id == req.job_id), None)
    if not job:
        raise HTTPException(status_code=404, detail=f"Job {req.job_id} not found")

    graph = jobs_mod.build()
    prompt = (
        f"Fetch my profile and job {req.job_id}, compute the match, "
        "then write ONLY the cover letter draft section — three short "
        "paragraphs as described in your instructions. "
        "Do not include headers or markdown, just the letter text."
    )

    try:
        result = await graph.ainvoke({"messages": [HumanMessage(content=prompt)]})
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))

    # Extract the final AI message content
    letter = next(
        (m.content for m in reversed(result.get("messages", [])) if isinstance(m, AIMessage) and m.content),
        None,
    )
    if not letter:
        raise HTTPException(status_code=500, detail="Agent did not produce a cover letter.")

    # Strip any leading section headers the agent may have included
    letter = re.sub(r"(?i)##?\s*cover letter.*?\n", "", letter).strip()

    return CoverLetterResponse(
        cover_letter=letter,
        company=job.company,
        role=job.role,
    )
