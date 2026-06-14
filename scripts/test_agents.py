"""Quick smoke-test: invoke each specialist agent with a representative prompt.

Usage:
    uv run python scripts/test_agents.py [coach|roadmap|resume|jobs|all]

Requires LLM_API_KEY and LLM_BASE_URL to be set in .env or the environment.
"""
from __future__ import annotations

import sys
import warnings

warnings.filterwarnings("ignore")

# Initialise DB before importing agents (agents import store at module level)
from app.store import init_db

init_db()

from langchain_core.messages import HumanMessage

import app.agents.coach as coach_agent
import app.agents.roadmap as roadmap_agent
import app.agents.resume as resume_agent
import app.agents.jobs as jobs_agent

# ── Test cases ────────────────────────────────────────────────────────────────

SAMPLE_RESUME = """\
Wong Jun Kai
wongj@email.com | github.com/wongjk | Kuala Lumpur, Malaysia

SUMMARY
Final-year Computer Science student seeking cloud engineering internship.

EXPERIENCE
IT Intern — StartupXYZ (Jun 2025 – Aug 2025)
- Helped migrate on-premise servers to AWS EC2
- Wrote Python scripts to automate daily reports

EDUCATION
B.Sc. Computer Science — Universiti Malaya (2023–2026)

SKILLS
Python, Linux, AWS (basic), Docker, Git

PROJECTS
Personal blog hosted on AWS S3 + CloudFront
"""

TESTS: dict[str, tuple] = {
    "coach": (
        coach_agent,
        "I'm feeling stuck. My readiness is 67% — what should I focus on this week?",
        None,
    ),
    "roadmap": (
        roadmap_agent,
        "Review my current roadmap and suggest a tighter plan that gets me job-ready in 14 weeks.",
        "structured_response",
    ),
    "resume": (
        resume_agent,
        f"Please review this resume:\n\n{SAMPLE_RESUME}",
        "structured_response",
    ),
    "jobs": (
        jobs_agent,
        "Analyse my fit for job 2 (Grab) and draft a cover letter.",
        None,
    ),
}


def run(agent_key: str) -> None:
    module, prompt, structured_key = TESTS[agent_key]
    print(f"\n{'=' * 60}")
    print(f"AGENT : {module.name}")
    print(f"DESC  : {module.description}")
    print(f"PROMPT: {prompt[:80]}{'...' if len(prompt) > 80 else ''}")
    print("=" * 60)

    graph = module.build()
    result = graph.invoke({"messages": [HumanMessage(content=prompt)]})

    if structured_key and structured_key in result:
        structured = result[structured_key]
        print("\n[STRUCTURED OUTPUT]")
        if hasattr(structured, "model_dump"):
            import json
            print(json.dumps(structured.model_dump(), indent=2, default=str))
        else:
            print(structured)
    else:
        final_msg = result["messages"][-1]
        print("\n[FINAL RESPONSE]")
        print(final_msg.content)

    print()


def main() -> None:
    target = sys.argv[1] if len(sys.argv) > 1 else "all"
    keys = list(TESTS.keys()) if target == "all" else [target]

    for key in keys:
        if key not in TESTS:
            print(f"Unknown agent '{key}'. Choose from: {', '.join(TESTS)} or 'all'")
            sys.exit(1)
        run(key)


if __name__ == "__main__":
    main()
