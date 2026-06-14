"""POST /api/interview/score — STAR answer scoring via a single structured LLM call.

Falls back to a keyword-based heuristic if the LLM is unavailable.
"""
from __future__ import annotations

from fastapi import APIRouter
from langchain_core.messages import HumanMessage, SystemMessage

from app.llm import get_llm
from app.models import InterviewScoreRequest, InterviewScoreResponse

router = APIRouter(prefix="/api/interview", tags=["interview"])

_SYSTEM = """\
You are an experienced interview coach scoring STAR-format behavioral answers.

Evaluate the answer on a 1–10 scale using these criteria:
- 1–3: Missing structure, vague, no result
- 4–6: Has some structure, limited specifics
- 7–8: Clear STAR, specific, measurable result
- 9–10: Exceptional — concrete numbers, clear impact, concise

Return JSON with exactly these fields (no other text):
{
  "score": <int 1-10>,
  "did_well": "<one specific positive observation>",
  "improve": "<one specific improvement with an example rewrite>",
  "overall": "<one sentence overall assessment>"
}
"""


def _heuristic_score(answer: str) -> InterviewScoreResponse:
    """Keyword-based fallback when LLM is unavailable."""
    words = len(answer.split())
    has_number = any(c.isdigit() for c in answer)
    has_result = any(w in answer.lower() for w in ["result", "outcome", "achieved", "improved", "reduced", "increased"])
    has_star = any(w in answer.lower() for w in ["situation", "task", "action", "result"])

    score = 4
    if words > 80:  score += 1
    if has_number:  score += 1
    if has_result:  score += 1
    if has_star:    score += 1
    score = min(score, 8)

    did_well = "Your answer has a reasonable length and covers the basic scenario." if words > 60 else "You provided an answer to the question."
    improve = (
        "Add a quantified result — for example: 'I reduced processing time by 30%.'"
        if not has_number
        else "Tighten your Situation segment to two sentences maximum."
    )
    return InterviewScoreResponse(
        score=score,
        did_well=did_well,
        improve=improve,
        overall=f"Score {score}/10 — {'solid foundation' if score >= 6 else 'needs more specificity and measurable outcomes'}.",
    )


@router.post("/score", response_model=InterviewScoreResponse)
async def score(req: InterviewScoreRequest) -> InterviewScoreResponse:
    llm = get_llm()

    try:
        # Use structured output if the model supports it; otherwise parse JSON from text
        from pydantic import BaseModel as _BM

        class _STARScore(_BM):
            score: int
            did_well: str
            improve: str
            overall: str

        structured = llm.with_structured_output(_STARScore)
        result: _STARScore = await structured.ainvoke([
            SystemMessage(content=_SYSTEM),
            HumanMessage(
                content=(
                    f"Category: {req.category}\n\n"
                    f"Question: {req.question}\n\n"
                    f"Answer: {req.answer}"
                )
            ),
        ])
        return InterviewScoreResponse(
            score=max(1, min(10, result.score)),
            did_well=result.did_well,
            improve=result.improve,
            overall=result.overall,
        )

    except Exception:
        # Fall back to heuristic so the endpoint never 500s due to LLM issues
        return _heuristic_score(req.answer)
