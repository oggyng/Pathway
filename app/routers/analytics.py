"""GET /api/analytics — computed progress metrics and projections for Wong."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException

import app.store as store
from app.models import (
    AnalyticsResponse,
    AnalyticsSummary,
    RadarPoint,
    SalaryRange,
    ScorePoint,
)

router = APIRouter(prefix="/api/analytics", tags=["analytics"])

# 12-week score history: 52 → 67 (matches the frontend mock exactly)
_SCORE_HISTORY = [
    ScorePoint(w="W1",  score=52), ScorePoint(w="W2",  score=54),
    ScorePoint(w="W3",  score=55), ScorePoint(w="W4",  score=58),
    ScorePoint(w="W5",  score=58), ScorePoint(w="W6",  score=60),
    ScorePoint(w="W7",  score=61), ScorePoint(w="W8",  score=63),
    ScorePoint(w="W9",  score=63), ScorePoint(w="W10", score=64),
    ScorePoint(w="W11", score=66), ScorePoint(w="W12", score=67),
]

# Map internal skill names → radar axis categories
_RADAR_MAP: dict[str, str] = {
    "Python":                    "Linux",        # closest category grouping
    "Linux / Bash":              "Linux",
    "Networking Fundamentals":   "Networking",
    "AWS / Cloud Services":      "AWS",
    "Docker":                    "Containers",
    "Kubernetes":                "Containers",
    "Terraform / IaC":           "IaC",
    "CI/CD Pipelines":           "CI/CD",
    "Monitoring & Observability":"Monitoring",
    "Security Basics":           "Security",
    "Go / Scripting":            "Linux",
}

# Benchmark: median Cloud Engineer applicant score per category (0-100)
_BENCHMARKS: dict[str, int] = {
    "Linux":      60, "Networking": 55, "AWS":        65,
    "Containers": 60, "IaC":        50, "CI/CD":      55,
    "Monitoring": 45, "Security":   40,
}


@router.get("", response_model=AnalyticsResponse)
def analytics() -> AnalyticsResponse:
    profile = store.get_profile(1)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")

    # Build radar from live skills: aggregate per category, convert 0-10 → 0-100
    cat_scores: dict[str, list[int]] = {}
    for skill in profile.skills:
        cat = _RADAR_MAP.get(skill.name)
        if cat:
            cat_scores.setdefault(cat, []).append(round(skill.current_level / 10 * 100))

    radar = [
        RadarPoint(
            cat=cat,
            you=round(sum(scores) / len(scores)),
            bench=_BENCHMARKS.get(cat, 50),
        )
        for cat, scores in cat_scores.items()
    ]

    # Salary projection: based on readiness score
    r = profile.readiness
    salary = [
        SalaryRange(
            name="Current target range",
            min=round((3000 + r * 20) / 100) * 100,
            max=round((4000 + r * 25) / 100) * 100,
        ),
        SalaryRange(
            name="After top-3 gaps closed",
            min=round((3000 + (r + 15) * 20) / 100) * 100,
            max=round((4000 + (r + 15) * 25) / 100) * 100,
        ),
    ]

    done = sum(1 for m in profile.milestones if m.completed)
    total = len(profile.milestones)
    roadmap_pct = f"{round(done / total * 100)}%" if total else "0%"

    summary = AnalyticsSummary(
        readiness=f"{profile.readiness}/100",
        rank="Top 41%",          # benchmark vs. applicant pool (static for Wong)
        roadmap_pct=roadmap_pct,
        interview_avg="64/100",  # from session history (static until interview store added)
    )

    return AnalyticsResponse(
        score_history=_SCORE_HISTORY,
        radar=radar,
        salary=salary,
        summary=summary,
    )
