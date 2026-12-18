"""Settings and the chat model factory for the QuickBasket support copilot.

Only this file creates a model. Every other file uses a model passed in.
"""

from __future__ import annotations

import os

from dotenv import load_dotenv
from langchain.chat_models import init_chat_model
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.rate_limiters import InMemoryRateLimiter

# The project keeps its settings in .env, so they win over stale shell variables.
load_dotenv(override=True)


def store_today() -> str:
    """Return the store's "today" as text, for example "2026-12-21"."""
    today = os.environ.get("STORE_TODAY", "").strip()
    if not today:
        raise ValueError("STORE_TODAY is missing. Set it in .env (see .env.example).")
    return today


def get_model() -> BaseChatModel:
    """Build the chat model named in MODEL, with retries and a rate limiter."""
    api_key = os.environ.get("GOOGLE_API_KEY", "").strip()
    if not api_key:
        raise ValueError("GOOGLE_API_KEY is missing. Set it in .env (see .env.example).")

    model_name = os.environ.get("MODEL", "").strip()
    if not model_name:
        raise ValueError("MODEL is missing. Set it in .env (see .env.example).")

    try:
        requests_per_minute = float(os.environ.get("REQUESTS_PER_MINUTE", "6"))
    except ValueError as exc:
        raise ValueError("REQUESTS_PER_MINUTE must be a number, for example 6.") from exc
    if requests_per_minute <= 0:
        raise ValueError("REQUESTS_PER_MINUTE must be greater than zero.")

    return init_chat_model(
        model_name,
        api_key=api_key,
        max_retries=2,
        rate_limiter=InMemoryRateLimiter(
            requests_per_second=requests_per_minute / 60.0,
            max_bucket_size=1,
        ),
    )


def _reply_text(message: AIMessage) -> str:
    """Return only the text of a reply, without hidden model signatures."""
    content = message.content
    if isinstance(content, str):
        return content
    return "".join(
        part.get("text", "")
        for part in content
        if isinstance(part, dict) and part.get("type") == "text"
    )


if __name__ == "__main__":
    print(_reply_text(get_model().invoke("Reply with just: OK")))
