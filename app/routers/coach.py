from fastapi import APIRouter, HTTPException
from langchain_core.messages import AIMessage, HumanMessage

from app.agents.orchestrator import build as build_orchestrator
from app.agents.orchestrator import extract_cards, extract_reply
from app.models import ChatMessage, ChatRequest, ChatResponse
from app.store import append_chat

router = APIRouter(prefix="/api/coach", tags=["coach"])


def _to_lc(history: list[ChatMessage]) -> list:
    """Convert API history to LangChain message objects."""
    out = []
    for msg in history:
        if msg.role == "user":
            out.append(HumanMessage(content=msg.content))
        else:
            out.append(AIMessage(content=msg.content))
    return out


@router.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest) -> ChatResponse:
    graph = build_orchestrator()

    lc_messages = _to_lc(req.history) + [HumanMessage(content=req.message)]

    try:
        result = await graph.ainvoke(
            {
                "messages": lc_messages,
                "step_count": 0,
                "cards": [],
                "profile": None,
            }
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))

    reply = extract_reply(result)
    cards = extract_cards(result)

    # Persist the exchange (fire-and-forget; failures don't break the response)
    try:
        append_chat(ChatMessage(role="user", content=req.message))
        append_chat(ChatMessage(role="assistant", content=reply))
    except Exception:
        pass

    updated_history = req.history + [
        ChatMessage(role="user", content=req.message),
        ChatMessage(role="assistant", content=reply),
    ]
    return ChatResponse(reply=reply, cards=cards, history=updated_history)
