"""resume_reviewer — scores resume text 0-100 and returns structured issues with fixes."""
from functools import lru_cache

from pydantic import BaseModel
from langchain.tools import tool
from langgraph.prebuilt import create_react_agent
from langgraph.graph.state import CompiledStateGraph

from app.llm import get_llm

name = "resume_reviewer"
description = (
    "Accepts raw resume text, parses it into sections, scores it 0-100 against "
    "tech-industry standards, and returns a prioritised list of issues with "
    "concrete fix suggestions."
)


# ── Local tools (no DB needed) ────────────────────────────────────────────────

@tool
def parse_resume_text(text: str) -> dict:
    """Extract structured sections from raw resume text.

    Returns a dict with keys: contact, summary, experience, education,
    skills, certifications, projects. Values are the verbatim text blocks
    found under each heading, or an empty string if absent.

    Args:
        text: The full resume as plain text.
    """
    import re

    headings = {
        "contact": r"(?i)(contact|personal info)",
        "summary": r"(?i)(summary|objective|profile)",
        "experience": r"(?i)(experience|work history|employment)",
        "education": r"(?i)(education|academic)",
        "skills": r"(?i)(skills|technical skills|competencies)",
        "certifications": r"(?i)(certif|licen)",
        "projects": r"(?i)(projects|portfolio)",
    }

    lines = text.splitlines()
    sections: dict[str, list[str]] = {k: [] for k in headings}
    current: str | None = None

    for line in lines:
        stripped = line.strip()
        matched = False
        for section, pattern in headings.items():
            if re.search(pattern, stripped) and len(stripped) < 60:
                current = section
                matched = True
                break
        if not matched and current:
            sections[current].append(line)

    return {k: "\n".join(v).strip() for k, v in sections.items()}


@tool
def score_resume(sections: dict, target_role: str = "Cloud Engineer") -> dict:
    """Compute a preliminary keyword-density score for a parsed resume.

    Returns a dict with: raw_score (0-100), keyword_hits (list of matched
    terms), keyword_misses (important terms not found), and word_count.

    Args:
        sections: Output from parse_resume_text.
        target_role: The role to benchmark against (default: Cloud Engineer).
    """
    CLOUD_KEYWORDS = {
        "aws", "azure", "gcp", "cloud", "terraform", "kubernetes", "k8s",
        "docker", "ci/cd", "devops", "linux", "python", "iac", "vpc",
        "s3", "ec2", "iam", "helm", "prometheus", "grafana", "ansible",
        "jenkins", "github actions", "monitoring", "observability",
    }

    full_text = " ".join(sections.values()).lower()
    word_count = len(full_text.split())
    hits = sorted(kw for kw in CLOUD_KEYWORDS if kw in full_text)
    misses = sorted(CLOUD_KEYWORDS - set(hits))

    # Simple heuristic: keyword density + section presence
    kw_score = min(60, len(hits) * 3)
    section_score = sum(10 for k in ["experience", "skills", "education"] if sections.get(k))
    raw_score = min(100, kw_score + section_score)

    return {
        "raw_score": raw_score,
        "keyword_hits": hits,
        "keyword_misses": misses[:10],
        "word_count": word_count,
    }


# ── Structured output schema ──────────────────────────────────────────────────

class ResumeIssue(BaseModel):
    section: str
    problem: str
    fix: str


class ResumeScore(BaseModel):
    """Structured output returned by the resume_reviewer agent."""

    score: int  # 0-100
    level: str  # "needs work" | "good foundation" | "strong" | "exceptional"
    issues: list[ResumeIssue]
    quick_wins: list[str]  # 3 highest-ROI changes the user can make today


_PROMPT = """\
You are a resume reviewer specialising in tech roles (cloud engineering, \
software development, DevOps).

Workflow (always follow this order):
1. Call parse_resume_text with the raw text provided by the user.
2. Call score_resume with the parsed sections and the target role.
3. Use the keyword analysis AND your own expert review of the section content \
   to produce a holistic assessment.
4. Return a ResumeScore with: an overall score (0-100), a level label, a list \
   of specific issues with fixes, and 3 quick wins.

Scoring guide:
- 0-40   Needs significant work (missing sections, vague bullets, no metrics)
- 41-70  Good foundation (present but not optimised)
- 71-90  Strong (clear impact, good keywords, ATS-friendly)
- 91-100 Exceptional (quantified impact, tailored, flawless)

For each issue: name the section, quote the problematic text (≤ 20 words), \
and give an exact rewrite suggestion.
"""


@lru_cache(maxsize=1)
def build() -> CompiledStateGraph:
    return create_react_agent(
        model=get_llm(),
        tools=[parse_resume_text, score_resume],
        prompt=_PROMPT,
        name=name,
        response_format=ResumeScore,
    )
