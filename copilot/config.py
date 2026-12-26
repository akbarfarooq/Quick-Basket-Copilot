"""Settings and the chat model factory for the QuickBasket support copilot.

Only this file creates a model. Every other file uses a model passed in.
"""

from __future__ import annotations

import os
import sys

from dotenv import load_dotenv
from langchain.chat_models import init_chat_model
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.rate_limiters import InMemoryRateLimiter
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from pinecone import Pinecone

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
        timeout=60,
        rate_limiter=InMemoryRateLimiter(
            requests_per_second=requests_per_minute / 60.0,
            max_bucket_size=1,
        ),
    )


def get_embeddings() -> GoogleGenerativeAIEmbeddings:
    """Build the embedding model named in EMBEDDING_MODEL."""
    api_key = os.environ.get("GOOGLE_API_KEY", "").strip()
    if not api_key:
        raise ValueError("GOOGLE_API_KEY is missing. Set it in .env (see .env.example).")

    model_name = os.environ.get("EMBEDDING_MODEL", "").strip()
    if not model_name:
        raise ValueError("EMBEDDING_MODEL is missing. Set it in .env (see .env.example).")

    try:
        dimension = int(os.environ.get("EMBEDDING_DIM", "768"))
    except ValueError as exc:
        raise ValueError("EMBEDDING_DIM must be a whole number, for example 768.") from exc
    if dimension <= 0:
        raise ValueError("EMBEDDING_DIM must be greater than zero.")

    return GoogleGenerativeAIEmbeddings(
        model=model_name,
        google_api_key=api_key,
        output_dimensionality=dimension,
    )


def get_vector_client() -> Pinecone:
    """Build the Pinecone client from the settings."""
    api_key = os.environ.get("PINECONE_API_KEY", "").strip()
    if not api_key:
        raise ValueError("PINECONE_API_KEY is missing. Set it in .env (see .env.example).")
    return Pinecone(api_key=api_key)


def check_rag() -> None:
    """Print the length of one embedding and check that Pinecone answers (P3)."""
    length = len(get_embeddings().embed_query("QuickBasket help center"))
    index_name = os.environ.get("PINECONE_INDEX", "").strip()
    if not index_name:
        raise ValueError("PINECONE_INDEX is missing. Set it in .env (see .env.example).")

    client = get_vector_client()
    index_names = {index.name for index in client.list_indexes()}
    if index_name not in index_names:
        raise ValueError(f"Pinecone index '{index_name}' was not found in your project.")
    print(f"Embedding length: {length}")
    print("Pinecone OK")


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
    if sys.argv[1:] == ["rag"]:
        check_rag()
    else:
        print(_reply_text(get_model().invoke("Reply with just: OK")))
