"""POST /api/roadmap/generate  — initial plan from roadmap agent
POST /api/roadmap/regenerate — re-plan with updated constraints
"""
from __future__ import annotations

import re
from fastapi import APIRouter, HTTPException
from langchain_core.messages import HumanMessage

import app.agents.roadmap as roadmap_mod
from app.models import (
    FrontendMilestone,
    Milestone,
    RoadmapAgentResponse,
    RoadmapGenerateRequest,
    RoadmapRegenerateRequest,
    RoadmapResource,
)
from app.store import get_roadmap

router = APIRouter(prefix="/api/roadmap", tags=["roadmap"])

# ── Skill keyword extractor ───────────────────────────────────────────────────

_SKILL_KWS: list[tuple[str, str]] = [
    ("aws", "AWS"), ("s3", "AWS"), ("ec2", "AWS"), ("iam", "AWS"), ("vpc", "AWS"),
    ("docker", "Docker"), ("compose", "Docker"),
    ("kubernetes", "Kubernetes"), ("k8s", "Kubernetes"), ("eks", "Kubernetes"), ("helm", "Kubernetes"),
    ("terraform", "Terraform"), ("iac", "IaC"),
    ("linux", "Linux"), ("bash", "Linux"), ("ssh", "Linux"),
    ("ci/cd", "CI/CD"), ("github actions", "CI/CD"), ("jenkins", "CI/CD"), ("pipeline", "CI/CD"),
    ("python", "Python"), ("scripting", "Python"),
    ("monitoring", "Monitoring"), ("grafana", "Monitoring"),
    ("prometheus", "Monitoring"), ("observability", "Monitoring"),
    ("security", "Security"), ("networking", "Networking"), ("cloud", "Cloud"),
    ("certification", "Certification"), ("certif", "Certification"),
]


def _extract_skills(text: str) -> list[str]:
    lower = text.lower()
    seen: set[str] = set()
    out: list[str] = []
    for kw, label in _SKILL_KWS:
        if kw in lower and label not in seen:
            out.append(label)
            seen.add(label)
    return out or [text.split()[0].capitalize()]


# ── Weeks-range helper ────────────────────────────────────────────────────────

def _weeks_str(start: int, end: int) -> str:
    return f"Wk {start}" if start == end else f"Wk {start}–{end}"


# ── Transform backend Milestone list → FrontendMilestone list ─────────────────

def _to_frontend(milestones: list[Milestone]) -> list[FrontendMilestone]:
    prev_week = 0
    statuses: list[str] = []
    found_active = found_upcoming = False

    for m in milestones:
        if m.completed:
            statuses.append("completed")
        elif not found_active:
            statuses.append("active")
            found_active = True
        elif not found_upcoming:
            statuses.append("upcoming")
            found_upcoming = True
        else:
            statuses.append("locked")

    result: list[FrontendMilestone] = []
    for i, (m, status) in enumerate(zip(milestones, statuses)):
        if m.due_weeks is not None and not m.completed:
            start = prev_week + 1
            end = m.due_weeks
            weeks = _weeks_str(start, end)
            prev_week = m.due_weeks
        elif m.completed:
            # Retroactively assign 2-week blocks for completed milestones
            c_idx = sum(1 for ms in milestones[:i] if ms.completed)
            weeks = _weeks_str(c_idx * 2 + 1, c_idx * 2 + 2)
        else:
            weeks = "TBD"

        progress = {
            "completed": 100, "active": 40, "upcoming": 0, "locked": 0
        }[status]

        # Dependency: nearest preceding non-completed milestone
        deps: list[str] | None = None
        if not m.completed and i > 0:
            prev_nc = next(
                (ms.title for ms in reversed(milestones[:i]) if not ms.completed),
                None,
            )
            if prev_nc:
                deps = [prev_nc]

        result.append(
            FrontendMilestone(
                id=m.id,
                weeks=weeks,
                title=m.title,
                status=status,
                progress=progress,
                why=m.description,
                skills=_extract_skills(m.title + " " + m.description),
                resources=[],        # populated by Learning Hub in future
                project=f"Complete a hands-on project for: {m.title}",
                deps=deps,
            )
        )
    return result


# ── Shared agent invocation ───────────────────────────────────────────────────

async def _run_roadmap_agent(prompt: str) -> RoadmapAgentResponse:
    graph = roadmap_mod.build()
    try:
        result = await graph.ainvoke({"messages": [HumanMessage(content=prompt)]})
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))

    plan = result.get("structured_response")
    if plan and hasattr(plan, "milestones"):
        milestones = plan.milestones
        summary = getattr(plan, "summary", "Roadmap updated.")
    else:
        # Fallback: read what the agent persisted to the store
        milestones = get_roadmap(1)
        summary = "Roadmap generated from your skills and target role."

    return RoadmapAgentResponse(
        milestones=_to_frontend(milestones),
        summary=summary,
    )


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.post("/generate", response_model=RoadmapAgentResponse)
async def generate(req: RoadmapGenerateRequest) -> RoadmapAgentResponse:
    prompt = (
        "Review my current skills and readiness, then generate an optimised "
        "career milestone plan that closes my highest-impact skill gaps first. "
        "Persist the plan and return a structured RoadmapPlan."
    )
    if req.constraint:
        prompt += f" Additional constraint: {req.constraint}"
    return await _run_roadmap_agent(prompt)


@router.post("/regenerate", response_model=RoadmapAgentResponse)
async def regenerate(req: RoadmapRegenerateRequest) -> RoadmapAgentResponse:
    prompt = (
        f"Regenerate my career roadmap with these updated parameters:\n"
        f"- Target role: {req.target_role}\n"
        f"- Seniority level: {req.seniority}\n"
        f"- Available time per week: {req.hours_per_week}\n"
        f"- Preferred learning style: {req.learning_style}\n\n"
        "Recalculate milestone timing to fit the weekly hours budget and "
        "match the learning style preference. Persist and return a structured RoadmapPlan."
    )
    return await _run_roadmap_agent(prompt)
