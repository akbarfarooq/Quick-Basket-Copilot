"""A scripted, offline chat model for tests (S6). It never uses the network."""

from __future__ import annotations

from collections.abc import Callable, Sequence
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
