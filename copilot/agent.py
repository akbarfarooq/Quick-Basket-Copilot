"""The QuickBasket support agent: its 5 tools and build_agent.

The tools wrap one Store, and every tool call is logged. No model is created
here: the model is passed in (only config.py may make one).
"""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from langchain.agents import create_agent
from langchain.agents.middleware import HumanInTheLoopMiddleware, ToolErrorMiddleware
from langchain_core.runnables import RunnableConfig
from langchain_core.tools import tool
from langgraph.checkpoint.memory import InMemorySaver

from copilot.logs import log_event
from copilot.store import Store

TOOL_NAMES = ["get_order", "find_products", "check_refund", "issue_refund", "create_ticket"]

_DATA_DIR = Path(__file__).resolve().parents[1] / "data"


def _text(value: Any) -> str:
    """The text the model reads back: a string as it is, anything else as JSON."""
    if isinstance(value, str):
        return value
    return json.dumps(value, ensure_ascii=False)


def _call_and_log(
    name: str,
    args: dict[str, Any],
    log_path: str,
    config: RunnableConfig,
    call: Callable[[], Any],
) -> Any:
    """Run one tool and log it: tool, args, ok, ms (L5).

    ok is false only when the tool raises. A business refusal is ok true.
    A raised error also writes an error line with where = the tool name.
    """
    thread_id = config.get("configurable", {}).get("thread_id")
    started = time.perf_counter()
    try:
        result = call()
    except Exception as error:
        elapsed = int((time.perf_counter() - started) * 1000)
        log_event(
            log_path,
            "tool_call",
            tool=name,
            args=args,
            ok=False,
            ms=elapsed,
            thread_id=thread_id,
        )
        log_event(
            log_path,
            "error",
            level="ERROR",
            where=name,
            error=str(error),
            thread_id=thread_id,
        )
        raise
    elapsed = int((time.perf_counter() - started) * 1000)
    log_event(
        log_path,
        "tool_call",
        tool=name,
        args=args,
        ok=True,
        ms=elapsed,
        thread_id=thread_id,
    )
    return result


def _make_tools(store: Store, log_path: str) -> list[Any]:
    """Build the 5 tools around one store and one log path (R24)."""

    @tool
    def get_order(order_id: str, config: RunnableConfig) -> str:
        """Look up one QuickBasket order by its ID, for example QB-1001.

        Use it for every order fact: status, dates, items, fees and total.
        order_id: the order ID the customer gave, in any accepted form.
        """
        order = _call_and_log(
            "get_order",
            {"order_id": order_id},
            log_path,
            config,
            lambda: store.get_order(order_id),
        )
        return _text(order) if order is not None else "not found"

    @tool
    def find_products(query: str, config: RunnableConfig) -> str:
        """Search QuickBasket products by part of the name or the SKU.

        Use it for product, price and stock questions. An empty query finds nothing.
        query: the text to search for.
        """
        products = _call_and_log(
            "find_products",
            {"query": query},
            log_path,
            config,
            lambda: store.find_products(query),
        )
        return _text(products)

    @tool
    def check_refund(
        order_id: str, sku: str, reason: str, config: RunnableConfig
    ) -> str:
        """Check if one item line can be refunded, and how much.

        Use it before promising a refund. It pays nothing.
        order_id: the order ID. sku: the item SKU.
        reason: damaged, wrong_item, missing, expired, not_working or changed_mind.
        """
        checked = _call_and_log(
            "check_refund",
            {"order_id": order_id, "sku": sku, "reason": reason},
            log_path,
            config,
            lambda: store.check_refund(order_id, sku, reason),
        )
        return _text(checked)

    @tool
    def issue_refund(
        order_id: str, sku: str, reason: str, config: RunnableConfig
    ) -> str:
        """Pay a refund for one item line. Staff must approve it first.

        Use it only after check_refund says the line is eligible.
        order_id: the order ID. sku: the item SKU. reason: the refund reason.
        """
        refund = _call_and_log(
            "issue_refund",
            {"order_id": order_id, "sku": sku, "reason": reason},
            log_path,
            config,
            lambda: store.issue_refund(order_id, sku, reason),
        )
        return _text(refund)

    @tool
    def create_ticket(
        summary: str,
        category: str,
        priority: str,
        config: RunnableConfig,
        order_id: str = "",
    ) -> str:
        """Create a ticket for QuickBasket staff when you cannot solve the problem.

        summary: 1 to 200 characters.
        category: order_status, refund, delivery_problem, product_question, complaint or other.
        priority: low, normal, high or urgent.
        order_id: optional order ID; leave it out when there is no order.
        """
        ticket = _call_and_log(
            "create_ticket",
            {
                "summary": summary,
                "category": category,
                "priority": priority,
                "order_id": order_id,
            },
            log_path,
            config,
            lambda: store.create_ticket(summary, category, priority, order_id or None),
        )
        return _text(ticket)

    return [get_order, find_products, check_refund, issue_refund, create_ticket]


def _tool_error(error: Exception, request: Any) -> str:
    """Tell the model how to recover from a broken tool (R28)."""
    name = ""
    if isinstance(getattr(request, "tool_call", None), dict):
        name = request.tool_call.get("name", "")
    return (
        f"The tool {name or 'unknown'} failed with {type(error).__name__}. "
        "Apologise to the customer and offer to create a ticket."
    )


def _instructions(store: Store) -> str:
    """The system prompt: policies, today's date and the behaviour rules (R25)."""
    policies = (_DATA_DIR / "policies.md").read_text(encoding="utf-8").strip()
    return (
        "You are the QuickBasket support copilot for staff in Karachi.\n"
        f"Today is {store.today.isoformat()}.\n\n"
        "Store policies:\n"
        f"{policies}\n\n"
        "How to behave:\n"
        "- Use a tool for every order fact. Never invent an order fact.\n"
        "- Check a refund before you promise it.\n"
        "- Reply in the customer's language: English, Urdu or Roman Urdu.\n"
        "- Talk only about QuickBasket.\n"
        "- Create a ticket when you cannot solve a problem.\n"
        "- After staff approve a refund, it is paid: tell the customer it is done, "
        "with the refund number and amount. Never say it is waiting for approval.\n"
        "- After staff reject a refund, tell the customer politely that it cannot be paid.\n"
    )


def build_agent(
    model: Any,
    store: Store,
    checkpointer: Any = None,
    log_path: str = "logs/copilot.jsonl",
) -> Any:
    """Build the support agent with 5 tools, memory, approval and logging.

    The refund approval pauses before issue_refund runs (G8). If no
    checkpointer is given, an in-memory saver is used.
    """
    return create_agent(
        model=model,
        tools=_make_tools(store, log_path),
        system_prompt=_instructions(store),
        middleware=[
            HumanInTheLoopMiddleware(interrupt_on={"issue_refund": True}),
            ToolErrorMiddleware(on_error=_tool_error),
        ],
        checkpointer=checkpointer if checkpointer is not None else InMemorySaver(),
    )
