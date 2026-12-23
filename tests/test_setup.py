"""Setup tests for S1 to S7. They never need .env or the network."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from langchain.agents import create_agent
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.tools import tool

from copilot import config
from pinecone import Pinecone
from tests.fakes import FakeChatModel, fake_embeddings, memory_vector_store

ROOT = Path(__file__).resolve().parents[1]


def test_S7_data_files_load() -> None:
    """The given data files load: 25 orders and 20 products."""
    orders: list[dict[str, Any]] = json.loads(
        (ROOT / "data" / "orders.json").read_text(encoding="utf-8")
    )
    products: list[dict[str, Any]] = json.loads(
        (ROOT / "data" / "products.json").read_text(encoding="utf-8")
    )
    assert len(orders) == 25
    assert len(products) == 20


def test_S6_fake_model_calls_one_tool_in_agent() -> None:
    """The fake model works inside create_agent and calls one tool."""

    @tool
    def get_order(order_id: str) -> str:
        """Look up an order by its ID."""
        return f"Order {order_id} found."

    fake = FakeChatModel(
        replies=[
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "get_order",
                        "args": {"order_id": "QB-1001"},
                        "id": "call_1",
                        "type": "tool_call",
                    }
                ],
            ),
            "Order QB-1001 found.",
        ]
    )
    agent = create_agent(model=fake, tools=[get_order])
    result = agent.invoke({"messages": [HumanMessage(content="Where is QB-1001?")]})

    assert any(isinstance(message, ToolMessage) for message in result["messages"])
    assert result["messages"][-1].content == "Order QB-1001 found."
    assert len(fake.calls) == 2


def test_S3_settings_read_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """Settings are read from the environment, including STORE_TODAY."""
    monkeypatch.setenv("STORE_TODAY", "2026-12-21")
    monkeypatch.setenv("GOOGLE_API_KEY", "test-key-not-real")
    monkeypatch.setenv("MODEL", "google_genai:gemini-3.1-flash-lite")
    monkeypatch.setenv("REQUESTS_PER_MINUTE", "6")

    assert config.store_today() == "2026-12-21"
    model = config.get_model()
    assert type(model).__name__ == "ChatGoogleGenerativeAI"
    assert model.rate_limiter is not None


def test_S4_get_model_raises_clearly_when_settings_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """get_model stops with a clear message if the key or model name is missing."""
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.delenv("MODEL", raising=False)

    with pytest.raises(ValueError, match="GOOGLE_API_KEY"):
        config.get_model()

    monkeypatch.setenv("GOOGLE_API_KEY", "test-key-not-real")
    with pytest.raises(ValueError, match="MODEL"):
        config.get_model()


def test_P3_get_embeddings_uses_embedding_dim(monkeypatch: pytest.MonkeyPatch) -> None:
    """get_embeddings builds the configured model with EMBEDDING_DIM numbers."""
    monkeypatch.setenv("GOOGLE_API_KEY", "test-key-not-real")
    monkeypatch.setenv("EMBEDDING_MODEL", "gemini-embedding-001")
    monkeypatch.setenv("EMBEDDING_DIM", "768")

    embeddings = config.get_embeddings()

    assert embeddings.model == "gemini-embedding-001"
    assert embeddings.output_dimensionality == 768


def test_P3_get_vector_client_reads_pinecone_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """get_vector_client needs PINECONE_API_KEY and builds a Pinecone client."""
    monkeypatch.delenv("PINECONE_API_KEY", raising=False)
    with pytest.raises(ValueError, match="PINECONE_API_KEY"):
        config.get_vector_client()

    monkeypatch.setenv("PINECONE_API_KEY", "test-key-not-real")
    assert isinstance(config.get_vector_client(), Pinecone)


def test_P4_fakes_embed_and_store_offline() -> None:
    """The fake embeddings are repeatable and work with an in-memory vector store."""
    embeddings = fake_embeddings()
    first = embeddings.embed_query("Refund policy")
    second = embeddings.embed_query("Refund policy")
    other = embeddings.embed_query("Delivery times")

    assert len(first) == 64
    assert first == second
    assert first != other

    store = memory_vector_store()
    store.add_texts(["Refund policy", "Delivery times"])
    hits = store.similarity_search("Refund policy", k=1)
    assert hits[0].page_content == "Refund policy"
