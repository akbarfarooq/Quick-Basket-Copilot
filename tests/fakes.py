"""A scripted, offline chat model for tests (S6). It never uses the network."""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from types import SimpleNamespace
from typing import Any

from langchain_core.callbacks import CallbackManagerForLLMRun
from langchain_core.embeddings import DeterministicFakeEmbedding
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.runnables import Runnable, RunnableLambda
from langchain_core.tools import BaseTool
from langchain_core.vectorstores import InMemoryVectorStore
from pydantic import BaseModel, Field, PrivateAttr


def fake_embeddings() -> DeterministicFakeEmbedding:
    """Return offline fake embeddings of 64 numbers for tests (P4)."""
    return DeterministicFakeEmbedding(size=64)


def memory_vector_store() -> InMemoryVectorStore:
    """Return an offline in-memory vector store for tests (P4)."""
    return InMemoryVectorStore(embedding=fake_embeddings())


def _cosine(a: Sequence[float], b: Sequence[float]) -> float:
    """Cosine similarity of two vectors, 0.0 when one is empty."""
    dot = sum(x * y for x, y in zip(a, b))
    length_a = math.sqrt(sum(x * x for x in a))
    length_b = math.sqrt(sum(x * x for x in b))
    return dot / (length_a * length_b) if length_a and length_b else 0.0


class FakeIndex:
    """An in-memory Pinecone index for tests. It never uses the network (K4)."""

    def __init__(self) -> None:
        self.vectors: dict[str, dict[str, Any]] = {}

    def upsert(self, vectors: list[dict[str, Any]], **kwargs: Any) -> dict[str, int]:
        """Store each vector with its metadata."""
        for item in vectors:
            self.vectors[item["id"]] = {
                "values": list(item["values"]),
                "metadata": dict(item.get("metadata", {})),
            }
        return {"upserted_count": len(vectors)}

    def delete(
        self,
        delete_all: bool = False,
        ids: list[str] | None = None,
        **kwargs: Any,
    ) -> None:
        """Remove every vector, or only the given ids."""
        if delete_all:
            self.vectors.clear()
        for vector_id in ids or []:
            self.vectors.pop(vector_id, None)

    def query(
        self,
        vector: Sequence[float],
        top_k: int = 3,
        include_metadata: bool = True,
        **kwargs: Any,
    ) -> Any:
        """Return the best matches, best first, like Pinecone."""
        matches = [
            SimpleNamespace(
                id=vector_id,
                score=_cosine(vector, item["values"]),
                metadata=item["metadata"] if include_metadata else None,
            )
            for vector_id, item in self.vectors.items()
        ]
        matches.sort(key=lambda match: match.score, reverse=True)
        return SimpleNamespace(matches=matches[:top_k])


class FakePinecone:
    """An in-memory stand-in for the Pinecone client used by knowledge.py."""

    def __init__(self, fail: bool = False) -> None:
        self.fail = fail
        self.indexes: dict[str, FakeIndex] = {}

    @property
    def index_names(self) -> set[str]:
        """The names of the indexes that exist now."""
        return set(self.indexes)

    def has_index(self, name: str) -> bool:
        """True when the index exists."""
        return name in self.indexes

    def list_indexes(self) -> list[Any]:
        """The indexes, shaped like Pinecone's IndexModel list."""
        return [SimpleNamespace(name=name) for name in self.indexes]

    def delete_index(self, name: str, **kwargs: Any) -> None:
        """Delete one index."""
        self.indexes.pop(name, None)

    def create_index(
        self,
        name: str,
        dimension: int | None = None,
        metric: str = "cosine",
        spec: Any = None,
        **kwargs: Any,
    ) -> Any:
        """Create an empty index."""
        self.indexes[name] = FakeIndex()
        return SimpleNamespace(name=name, dimension=dimension, metric=metric)

    def Index(self, name: str, **kwargs: Any) -> FakeIndex:
        """Open an index by name, like Pinecone's client."""
        if self.fail:
            raise ConnectionError("Pinecone is not reachable in this test.")
        if name not in self.indexes:
            raise KeyError(f"Index {name} does not exist.")
        return self.indexes[name]


def fake_pinecone(fail: bool = False) -> FakePinecone:
    """Return an offline in-memory Pinecone client for tests (K4)."""
    return FakePinecone(fail=fail)


def _as_message(reply: Any, index: int) -> AIMessage:
    """Turn one scripted reply into an AIMessage."""
    if isinstance(reply, AIMessage):
        return reply
    if isinstance(reply, str):
        return AIMessage(content=reply)
    if isinstance(reply, dict):
        if "tool_calls" in reply:
            return AIMessage(content=reply.get("content", ""), tool_calls=reply["tool_calls"])
        name = reply.get("tool", reply.get("name"))
        if not name:
            raise ValueError("A tool-call reply needs a 'tool' name and 'args'.")
        return AIMessage(
            content="",
            tool_calls=[
                {
                    "name": name,
                    "args": reply.get("args", {}),
                    "id": f"call_{index}",
                    "type": "tool_call",
                }
            ],
        )
    raise TypeError("A reply must be a string, an AIMessage or a tool-call dict.")


class FakeChatModel(BaseChatModel):
    """Returns replies scripted in advance and records every message list it gets.

    ``replies`` entries can be plain text (a string), one tool call
    (``{"tool": "name", "args": {...}}``), or an ``AIMessage``. Entries in
    ``structured_outputs`` are returned by ``with_structured_output``.
    """

    replies: list[Any] = Field(default_factory=list)
    structured_outputs: list[Any] = Field(default_factory=list)
    calls: list[list[BaseMessage]] = Field(default_factory=list)

    _reply_index: int = PrivateAttr(default=0)
    _structured_index: int = PrivateAttr(default=0)

    def bind_tools(
        self,
        tools: Sequence[BaseTool | dict[str, Any] | Callable[..., Any]],
        *,
        tool_choice: str | None = None,
        **kwargs: Any,
    ) -> FakeChatModel:
        """Accept tools so the fake works inside ``create_agent``."""
        return self

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        self.calls.append(list(messages))
        if self._reply_index >= len(self.replies):
            raise ValueError("FakeChatModel ran out of scripted replies.")
        reply = self.replies[self._reply_index]
        self._reply_index += 1
        message = _as_message(reply, self._reply_index)
        return ChatResult(generations=[ChatGeneration(message=message)])

    def with_structured_output(
        self,
        schema: type[BaseModel] | dict[str, Any],
        *,
        method: str | None = None,
        include_raw: bool = False,
        **kwargs: Any,
    ) -> Runnable:
        """Return the next scripted object for the triage bonus (offline)."""

        def _next(value: Any) -> Any:
            if isinstance(value, list):
                self.calls.append(list(value))
            if self._structured_index >= len(self.structured_outputs):
                raise ValueError("FakeChatModel ran out of scripted structured outputs.")
            result = self.structured_outputs[self._structured_index]
            self._structured_index += 1
            return result

        return RunnableLambda(_next)

    @property
    def _llm_type(self) -> str:
        """Identify this model in LangChain logs."""
        return "fake"


# --- Phase 2 customer assistant fakes (Feature 5) ---------------------------

HELP_CHUNKS: dict[str, dict[str, Any]] = {
    "delivery": {
        "text": "The delivery fee is Rs 150 per order. Delivery is free when the items in your order cost Rs 5,000 or more.",
        "source": "Delivery times and fees › Delivery fee",
        "file": "03-delivery-times-and-fees.md",
        "score": 0.91,
    },
    "hours": {
        "text": "We deliver from 9:00 AM to 9:00 PM, every day, including Sundays.",
        "source": "Delivery times and fees › Delivery hours",
        "file": "03-delivery-times-and-fees.md",
        "score": 0.90,
    },
    "support": {
        "text": "Our team works from 9:00 AM to 11:00 PM, every day. The chat assistant answers at any time.",
        "source": "Support hours and talking to a person › Support hours",
        "file": "16-support-hours-and-contact.md",
        "score": 0.89,
    },
    "payment": {
        "text": "We do not accept JazzCash, Easypaisa or bank transfer yet.",
        "source": "Payment methods › What we do not accept yet",
        "file": "06-payment-methods.md",
        "score": 0.88,
    },
    "privacy": {
        "text": "We keep your name, phone number, area and orders so we can deliver to you.",
        "source": "Privacy and your data › What we keep",
        "file": "17-privacy.md",
        "score": 0.87,
    },
    "refund": {
        "text": "Refunds of Rs 1,000 or less are approved automatically when every rule is met. Bigger refunds are checked by our team, who reply within 24 hours.",
        "source": "Refund policy › How refunds are approved",
        "file": "07-refund-policy.md",
        "score": 0.86,
    },
    "kettle": {
        "text": "Karachi's water leaves white limescale. Once a month, boil half water and half white vinegar, leave it for an hour, then rinse well.",
        "source": "Electric kettle care › Removing limescale",
        "file": "12-kettle-care.md",
        "score": 0.85,
    },
    "roman_urdu_refund": {
        "text": "Delivered order ki cheez ka refund chat mein maangein. 1,000 rupay tak ka refund foran approve hota hai.",
        "source": "Aam sawalat (FAQ in Roman Urdu) › Refund kaise milta hai?",
        "file": "19-aam-sawalat.md",
        "score": 0.84,
    },
}


def help_answer(*keys: str) -> dict[str, Any]:
    """A HelpSearch-shaped answer with the named real help chunks."""
    return {"found": True, "results": [HELP_CHUNKS[key] for key in keys], "error": None}


class FakeHelpSearch:
    """A fixed help search for tests; no embeddings and no network (K6 to K8)."""

    def __init__(
        self,
        results: list[dict[str, Any]] | None = None,
        found: bool = True,
        error: str | None = None,
        raises: bool = False,
        answers: list[dict[str, Any]] | None = None,
    ) -> None:
        self.results = list(results or [])
        self.found = found
        self.error = error
        self.raises = raises
        self.answers = list(answers or [])
        self.queries: list[str] = []

    def search(self, query: str) -> dict[str, Any]:
        """Return the fixed answer, or raise like a broken help center."""
        self.queries.append(query)
        if self.raises:
            raise RuntimeError("The help center broke.")
        if self.answers:
            return self.answers.pop(0)
        return {"found": self.found, "results": list(self.results), "error": self.error}


class FakeDesk:
    """An in-memory stand-in for the Feature 6 ticket desk, used by Feature 5 tests."""

    def __init__(self) -> None:
        self.tickets: dict[str, dict[str, Any]] = {}
        self._next = 1

    def _open_for(
        self, customer_id: str, order_id: str | None, reason: str
    ) -> dict[str, Any] | None:
        """T7: the open ticket for this order, or for this reason without an order."""
        for ticket in self.tickets.values():
            if ticket["customer_id"] != customer_id:
                continue
            if ticket["status"] not in ("open", "in_progress", "waiting_on_customer"):
                continue
            if order_id is not None and ticket["order_id"] == order_id:
                return ticket
            if order_id is None and ticket["order_id"] is None and ticket["reason"] == reason:
                return ticket
        return None

    def create(
        self,
        customer_id: str,
        reason: str,
        summary: str,
        category: str = "other",
        priority: str | None = None,
        order_id: str | None = None,
        chat_summary: str = "",
        refund: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Create a ticket, or add a note to the open one (T7)."""
        existing = self._open_for(customer_id, order_id, reason)
        if existing is not None:
            self.add_note(existing["ticket_id"], summary)
            return {
                "ok": True,
                "ticket_id": existing["ticket_id"],
                "status": existing["status"],
                "existing": True,
            }
        ticket_id = f"T-{self._next:04d}"
        self._next += 1
        self.tickets[ticket_id] = {
            "ticket_id": ticket_id,
            "customer_id": customer_id,
            "order_id": order_id,
            "reason": reason,
            "category": category,
            "priority": priority or "normal",
            "summary": summary,
            "status": "open",
            "staff_reply": "",
            "internal_note": "",
            "chat_summary": chat_summary,
            "refund": refund,
        }
        return {"ok": True, "ticket_id": ticket_id, "status": "open", "existing": False}

    def get(self, ticket_id: str) -> dict[str, Any] | None:
        """One ticket with all its fields."""
        return self.tickets.get(ticket_id)

    def for_customer(self, customer_id: str) -> list[dict[str, Any]]:
        """T10: only the customer's own fields, never the internal note."""
        return [
            {
                "ticket_id": ticket["ticket_id"],
                "status": ticket["status"],
                "summary": ticket["summary"],
                "order_id": ticket["order_id"],
                "staff_reply": ticket["staff_reply"],
            }
            for ticket in self.tickets.values()
            if ticket["customer_id"] == customer_id
        ]

    def set_status(self, ticket_id: str, status: str) -> dict[str, Any]:
        """Change one ticket's status."""
        ticket = self.tickets.get(ticket_id)
        if ticket is None:
            return {"ok": False, "error": "Unknown ticket."}
        ticket["status"] = status
        return {"ok": True}

    def reply(self, ticket_id: str, text: str) -> dict[str, Any]:
        """Save a staff reply; the ticket waits for the customer."""
        ticket = self.tickets[ticket_id]
        ticket["staff_reply"] = text
        ticket["status"] = "waiting_on_customer"
        return {"ok": True}

    def add_note(self, ticket_id: str, text: str) -> dict[str, Any]:
        """Add to the internal note."""
        ticket = self.tickets[ticket_id]
        ticket["internal_note"] = f"{ticket['internal_note']} {text}".strip()
        return {"ok": True}
