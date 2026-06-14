"""Returns a configured LangChain chat model.

Points at any OpenAI-compatible endpoint via LLM_BASE_URL / LLM_API_KEY /
LLM_MODEL in app/config.py (or the .env file).
"""
from functools import lru_cache

from langchain.chat_models import init_chat_model
from langchain_core.language_models import BaseChatModel

from app.config import settings


@lru_cache(maxsize=1)
def get_llm() -> BaseChatModel:
    return init_chat_model(
        model=settings.LLM_MODEL,
        model_provider="openai",
        base_url=settings.LLM_BASE_URL,
        api_key=settings.LLM_API_KEY,
        temperature=0.3,
    )
