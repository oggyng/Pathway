from __future__ import annotations
from typing import Literal
from pydantic import BaseModel


class Skill(BaseModel):
    name: str
    current_level: int   # 0-10
    required_level: int  # 0-10


class Milestone(BaseModel):
    id: int
    title: str
    description: str
    completed: bool = False
    due_weeks: int | None = None  # weeks from today


class Job(BaseModel):
    id: int
    company: str
    role: str
    match_pct: int  # 0-100
    location: str
    type: Literal["full-time", "internship", "contract"] = "full-time"


class Profile(BaseModel):
    id: int
    name: str
    age: int
    current_role: str
    target_role: str
    readiness: int  # 0-100
    skills: list[Skill]
    milestones: list[Milestone]
    jobs: list[Job]


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str


# ── Request / Response schemas ────────────────────────────────────────────────

class ProfileResponse(BaseModel):
    profile: Profile


class RoadmapResponse(BaseModel):
    milestones: list[Milestone]


class RoadmapUpdateRequest(BaseModel):
    milestones: list[Milestone]


class JobsResponse(BaseModel):
    jobs: list[Job]


class ChatRequest(BaseModel):
    message: str
    history: list[ChatMessage] = []


class ChatResponse(BaseModel):
    reply: str
    cards: list[dict] = []
    history: list[ChatMessage]


class HealthResponse(BaseModel):
    status: str
    version: str


# ── Roadmap (frontend shape) ──────────────────────────────────────────────────

class RoadmapResource(BaseModel):
    t: str  # title  — matches frontend field names exactly
    s: str  # source
    d: str  # duration


class FrontendMilestone(BaseModel):
    id: int
    weeks: str                      # "Wk 1–2"
    title: str
    status: Literal["completed", "active", "upcoming", "locked"]
    progress: int                   # 0-100
    why: str                        # rationale shown in the timeline
    skills: list[str]               # badge labels
    resources: list[RoadmapResource]
    project: str
    deps: list[str] | None = None   # titles of prerequisite milestones


class RoadmapGenerateRequest(BaseModel):
    constraint: str | None = None   # optional extra instruction for the agent


class RoadmapRegenerateRequest(BaseModel):
    target_role: str = "Cloud Engineer"
    seniority: str = "Fresh Graduate (0–1 years)"
    hours_per_week: str = "8h"
    learning_style: str = "Mixed"


class RoadmapAgentResponse(BaseModel):
    milestones: list[FrontendMilestone]
    summary: str


# ── Resume ────────────────────────────────────────────────────────────────────

class ResumeSection(BaseModel):
    name: str
    score: int                  # 0-100 for this section
    found: str                  # what the analyzer found
    issues: list[str]
    fixes: list[str]


class SubScores(BaseModel):
    ats: int        # ATS compatibility
    content: int    # content quality
    alignment: int  # alignment to target role


class ResumeAnalyzeRequest(BaseModel):
    resume_text: str


class QuickFix(BaseModel):
    points: str     # e.g. "+6 pts"
    text: str


class ResumeAnalyzeResponse(BaseModel):
    score: int
    level: str
    sub_scores: SubScores
    sections: list[ResumeSection]
    quick_fixes: list[QuickFix]


# ── Jobs ──────────────────────────────────────────────────────────────────────

class JobMatchRequest(BaseModel):
    job_id: int


class MatchSkill(BaseModel):
    skill: str
    your_level: str     # e.g. "Proficient"
    required_level: str # e.g. "Intermediate"


class GapSkill(BaseModel):
    skill: str
    status: str   # e.g. "Beginner → need Intermediate"
    note: str     # e.g. "Closes in ~2 weeks on your roadmap"


class JobMatchResponse(BaseModel):
    job_id: int
    company: str
    role: str
    match_pct: int
    match_skills: list[MatchSkill]
    gap_skills: list[GapSkill]
    why_you_match: list[str]
    apply_threshold: int = 80


class CoverLetterRequest(BaseModel):
    job_id: int


class CoverLetterResponse(BaseModel):
    cover_letter: str
    company: str
    role: str


# ── Analytics ─────────────────────────────────────────────────────────────────

class ScorePoint(BaseModel):
    w: str      # "W1" … "W12"
    score: int


class RadarPoint(BaseModel):
    cat: str
    you: int    # 0-100 percentage
    bench: int  # median applicant benchmark


class SalaryRange(BaseModel):
    name: str
    min: int
    max: int


class AnalyticsSummary(BaseModel):
    readiness: str      # "67/100"
    rank: str           # "Top 41%"
    roadmap_pct: str    # "23%"
    interview_avg: str  # "64/100"


class AnalyticsResponse(BaseModel):
    score_history: list[ScorePoint]
    radar: list[RadarPoint]
    salary: list[SalaryRange]
    summary: AnalyticsSummary


# ── Interview ─────────────────────────────────────────────────────────────────

class InterviewScoreRequest(BaseModel):
    question: str
    answer: str
    category: str = "Behavioral"


class InterviewScoreResponse(BaseModel):
    score: int          # 1-10
    did_well: str
    improve: str
    overall: str
