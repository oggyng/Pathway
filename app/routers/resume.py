"""POST /api/resume/analyze — score resume text via the resume_reviewer agent."""
from __future__ import annotations

from collections import defaultdict

from fastapi import APIRouter, HTTPException
from langchain_core.messages import HumanMessage

import app.agents.resume as resume_mod
from app.models import (
    QuickFix,
    ResumeAnalyzeRequest,
    ResumeAnalyzeResponse,
    ResumeSection,
    SubScores,
)

router = APIRouter(prefix="/api/resume", tags=["resume"])


def _to_resume_response(score_obj) -> ResumeAnalyzeResponse:
    """Transform ResumeScore (agent structured output) → ResumeAnalyzeResponse."""
    # Group issues by section
    sections: dict[str, dict] = defaultdict(
        lambda: {"found": "", "issues": [], "fixes": []}
    )
    for issue in score_obj.issues:
        sections[issue.section]["issues"].append(issue.problem)
        sections[issue.section]["fixes"].append(issue.fix)

    # Assign section scores: deduct 5 per issue, floor at 40
    section_list = [
        ResumeSection(
            name=name,
            score=max(40, 80 - len(data["issues"]) * 5),
            found=data["found"] or f"Content found in the {name} section.",
            issues=data["issues"],
            fixes=data["fixes"],
        )
        for name, data in sections.items()
    ]

    base = score_obj.score
    sub = SubScores(
        ats=max(0, min(100, base - 4)),
        content=max(0, min(100, base + 2)),
        alignment=max(0, min(100, base + 6)),
    )

    # Assign estimated point gains to quick wins (6, 5, 4 pts)
    pt_gains = [6, 5, 4]
    quick_fixes = [
        QuickFix(points=f"+{pt_gains[min(i, 2)]} pts", text=win)
        for i, win in enumerate(score_obj.quick_wins[:3])
    ]

    return ResumeAnalyzeResponse(
        score=base,
        level=score_obj.level,
        sub_scores=sub,
        sections=section_list,
        quick_fixes=quick_fixes,
    )


@router.post("/analyze", response_model=ResumeAnalyzeResponse)
async def analyze(req: ResumeAnalyzeRequest) -> ResumeAnalyzeResponse:
    graph = resume_mod.build()
    prompt = f"Please review and score this resume:\n\n{req.resume_text}"

    try:
        result = await graph.ainvoke({"messages": [HumanMessage(content=prompt)]})
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))

    score_obj = result.get("structured_response")
    if score_obj is None:
        raise HTTPException(status_code=500, detail="Agent did not return a scored result.")

    return _to_resume_response(score_obj)
