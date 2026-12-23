"""The QuickBasket support copilot in the terminal.

Commands:
  uv run python -m copilot.cli chat
  uv run python -m copilot.cli logs
  uv run python -m copilot.cli logs --last 20
"""

from __future__ import annotations

import argparse
import json
import os
import uuid
from pathlib import Path
from typing import Any

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.types import Command

from copilot.agent import build_agent
from copilot.config import get_embeddings, get_model, get_vector_client
from copilot.knowledge import build_index
from copilot.logs import log_event, summarize_logs
from copilot.store import Store
from copilot.tickets import (
    TicketDesk,
    approve_refund_ticket,
    reject_refund_ticket,
)

LOG_PATH = "logs/copilot.jsonl"

POLITE_STOP = (
    "Sorry, I cannot continue with this request. "
    "Please create a ticket and our staff will help you."
)


def _polite(reply: str) -> str:
    """Turn a limit message into the polite stop sentence (G9)."""
    lowered = reply.lower()
    if "call limit" in lowered or "limit reached" in lowered or "limit exceeded" in lowered:
        return POLITE_STOP
    return reply


def _final_reply(agent: Any, config: dict[str, Any], reply: str) -> str:
    """The last reply in the chat, including blocked and limit messages."""
    try:
        messages = agent.get_state(config).values.get("messages", [])
    except Exception:
        return reply
    for message in reversed(messages):
        if isinstance(message, AIMessage):
            text = _reply_text(message)
            if text:
                return text
    return reply


def _reply_text(message: AIMessage) -> str:
    """Only the text of a reply, without hidden model signatures."""
    content = message.content
    if isinstance(content, str):
        return content
    return "".join(
        part.get("text", "")
        for part in content
        if isinstance(part, dict) and part.get("type") == "text"
    )


def _ask_approval(actions: list[dict[str, Any]], store: Store) -> list[dict[str, Any]]:
    """Show each pending refund and collect the staff decisions (G8)."""
    decisions: list[dict[str, Any]] = []
    for action in actions:
        args = action.get("args", {})
        order_id = str(args.get("order_id", ""))
        sku = str(args.get("sku", ""))
        reason = str(args.get("reason", ""))
        checked = store.check_refund(order_id, sku, reason)
        print("Refund waiting for your decision:")
        print(f"  Order {order_id}  Item {sku}  Reason {reason}")
        print(f"  Amount Rs {checked['amount']}  ({checked['message']})")
        while True:
            answer = input("Approve or reject? [a/r]: ").strip().lower()
            if answer == "a":
                decisions.append({"type": "approve"})
                break
            if answer == "r":
                while True:
                    reason_text = input("Reason for rejecting: ").strip()
                    if reason_text:
                        decisions.append({"type": "reject", "message": reason_text})
                        break
                    print("A reason is needed to reject.")
                break
            print("Please answer a or r.")
    return decisions


def _run_turn(agent: Any, text: str, thread_id: str, store: Store) -> str:
    """Run one customer message, showing tool steps and handling approvals."""
    config = {"configurable": {"thread_id": thread_id}}
    step: Any = {"messages": [HumanMessage(content=text)]}
    reply = ""
    while True:
        interrupted: Any = None
        for chunk in agent.stream(step, config=config, stream_mode="updates"):
            if "__interrupt__" in chunk:
                interrupted = chunk["__interrupt__"]
                continue
            for node, update in chunk.items():
                if not isinstance(update, dict):
                    continue
                for message in update.get("messages", []):
                    if node == "tools" and isinstance(message, ToolMessage):
                        print(f"[tool] {message.name}")
                    elif isinstance(message, AIMessage):
                        text_part = _reply_text(message)
                        if text_part:
                            reply = text_part
        if interrupted is None:
            return _polite(_final_reply(agent, config, reply))

        actions = interrupted[0].value["action_requests"]
        decisions = _ask_approval(actions, store)
        for action, decision in zip(actions, decisions):
            log_event(
                LOG_PATH,
                "approval",
                tool=action["name"],
                decision=decision["type"],
                reason=decision.get("message", ""),
                thread_id=thread_id,
            )
        step = Command(resume={"decisions": decisions})


def chat() -> None:
    """The staff chat: new starts a chat, exit stops (R27)."""
    model = get_model()
    store = Store()
    agent = build_agent(model, store, log_path=LOG_PATH)
    thread_id = uuid.uuid4().hex[:8]
    print("QuickBasket support copilot. Type new for a new chat, exit to stop.")
    while True:
        try:
            text = input("You: ")
        except (EOFError, KeyboardInterrupt):
            print()
            return
        command = text.strip().lower()
        if command == "exit":
            return
        if command == "new":
            thread_id = uuid.uuid4().hex[:8]
            print("New chat started.")
            continue
        if not command:
            continue

        log_event(LOG_PATH, "message_in", text=text, chars=len(text), thread_id=thread_id)
        try:
            reply = _run_turn(agent, text, thread_id, store)
        except Exception as error:  # a failed model call must not end the chat (R28-c)
            log_event(
                LOG_PATH,
                "error",
                level="ERROR",
                where="model",
                error=str(error),
                thread_id=thread_id,
            )
            print("Sorry, something went wrong. Please try again.")
            continue
        log_event(LOG_PATH, "message_out", text=reply, thread_id=thread_id)
        print(f"Copilot: {reply}")


def rebuild_index() -> None:
    """Rebuild the help center index and print the counts (K5)."""
    collection = os.environ.get("PINECONE_INDEX", "quickbasket_help")
    counts = build_index(get_vector_client(), get_embeddings(), collection=collection)
    print(f"{counts['pages']} pages, {counts['chunks']} chunks")


def _detail(value: Any) -> str:
    """One log value in a readable form, without JSON braces or quotes."""
    if isinstance(value, dict):
        return ", ".join(f"{key}={_detail(item)}" for key, item in value.items())
    if isinstance(value, list):
        return ", ".join(_detail(item) for item in value)
    return str(value)


def _readable(entry: dict[str, Any]) -> str:
    """One log line for staff: time, level, event and the key details (L8)."""
    details = " ".join(
        f"{key}={_detail(value)}"
        for key, value in entry.items()
        if key not in ("time", "level", "event")
    )
    head = f"{entry.get('time', '')}  {str(entry.get('level', '')):<8} {str(entry.get('event', '')):<20}"
    return f"{head} {details}".rstrip()


def show_logs(last: int | None) -> None:
    """Print the summary, or the last N readable lines (L7, L8)."""
    if last is None:
        summary = summarize_logs(LOG_PATH)
        print(f"messages in: {summary['messages_in']}   messages out: {summary['messages_out']}")
        print(f"tool calls: {summary['tool_calls']}   tool errors: {summary['tool_errors']}")
        print(
            f"blocked: {summary['blocked']}   refunds approved: {summary['refunds_approved']}"
            f"   refunds rejected: {summary['refunds_rejected']}"
        )
        print(f"errors: {summary['errors']}")
        return

    path = Path(LOG_PATH)
    if not path.exists():
        return
    lines = [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    for line in lines[-last:]:
        try:
            entry = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(entry, dict):
            print(_readable(entry))


def _desk_and_store() -> tuple[TicketDesk, Store]:
    """The desk and the store on the database from the settings (T1)."""
    db_path = os.environ.get("DB_PATH", "db/quickbasket.db")
    return TicketDesk(db_path), Store(db_path=db_path)


def _one_line(text: Any) -> str:
    """One text on one line, for the terminal."""
    return " ".join(str(text).split())


def _log_ticket(ticket: dict[str, Any] | None, status: str) -> None:
    """Log a staff change of one ticket (T12)."""
    if ticket is None:
        return
    log_event(
        LOG_PATH,
        "ticket_updated",
        ticket_id=ticket["ticket_id"],
        status=status,
        customer_id=ticket["customer_id"],
    )


def staff_tickets() -> None:
    """List the open tickets: urgent first, then oldest first (T11)."""
    desk, _ = _desk_and_store()
    for ticket in desk.open_tickets():
        print(
            f"{ticket['ticket_id']}  {ticket['priority']:<6} {ticket['status']:<18} "
            f"{ticket['customer_id']}  {ticket['order_id'] or '-'}  "
            f"{_one_line(ticket['summary'])}"
        )


def staff_ticket(ticket_id: str) -> None:
    """Show one ticket with all its details (T11)."""
    desk, _ = _desk_and_store()
    ticket = desk.get(ticket_id)
    if ticket is None:
        print(f"Unknown ticket {ticket_id}.")
        return
    print(f"{ticket['ticket_id']}  {ticket['priority']}  {ticket['status']}")
    print(
        f"customer {ticket['customer_id']}  order {ticket['order_id'] or '-'}  "
        f"reason {ticket['reason']}  category {ticket['category']}"
    )
    print(f"summary {ticket['summary']}")
    if ticket["sku"] is not None:
        print(f"refund sku {ticket['sku']}  amount {ticket['amount']}")
    print(f"chat summary {ticket['chat_summary']}")
    print(f"created {ticket['created_at']}  updated {ticket['updated_at']}")
    print(f"staff reply {ticket['staff_reply'] or '(empty)'}")
    print(f"internal note {ticket['internal_note'] or '(empty)'}")


def staff_reply(ticket_id: str, text: str) -> None:
    """Reply to a ticket; it waits for the customer (T11)."""
    desk, _ = _desk_and_store()
    ticket = desk.get(ticket_id)
    result = desk.reply(ticket_id, text)
    if not result.get("ok"):
        print(result.get("error", "The reply failed."))
        return
    _log_ticket(ticket, "waiting_on_customer")
    print(f"Replied to {ticket_id}.")


def staff_status(ticket_id: str, status: str) -> None:
    """Change one ticket's status along the T3 moves."""
    desk, _ = _desk_and_store()
    ticket = desk.get(ticket_id)
    result = desk.set_status(ticket_id, status)
    if not result.get("ok"):
        print(result.get("error", "The change failed."))
        return
    _log_ticket(ticket, status)
    print(f"{ticket_id} is {status}.")


def staff_approve(ticket_id: str) -> None:
    """Approve a refund ticket; the store checks every rule again (T11)."""
    desk, store = _desk_and_store()
    ticket = desk.get(ticket_id)
    result = approve_refund_ticket(desk, store, ticket_id)
    if not result.get("ok"):
        print(f"Nothing was paid: {result.get('error', 'the refund was refused')}")
        return
    log_event(
        LOG_PATH,
        "refund_paid",
        refund_id=result["refund_id"],
        amount=result["amount"],
        customer_id=ticket["customer_id"] if ticket else None,
    )
    _log_ticket(ticket, "resolved")
    print(f"Refund {result['refund_id']} paid: Rs {result['amount']}.")


def staff_reject(ticket_id: str, reason: str) -> None:
    """Reject a refund ticket with a reason (T11)."""
    desk, _ = _desk_and_store()
    ticket = desk.get(ticket_id)
    result = reject_refund_ticket(desk, ticket_id, reason)
    if not result.get("ok"):
        print(result.get("error", "The rejection failed."))
        return
    _log_ticket(ticket, "resolved")
    print(f"{ticket_id} rejected and resolved.")


def main(argv: list[str] | None = None) -> None:
    """Parse the command line and run one command."""
    parser = argparse.ArgumentParser(prog="copilot")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("chat", help="staff chat with the copilot")
    commands.add_parser("rebuild-index", help="rebuild the help center index")
    logs = commands.add_parser("logs", help="show the log summary")
    logs.add_argument("--last", type=int, default=None, help="show the last N lines")
    staff = commands.add_parser("staff", help="the staff ticket desk")
    staff_commands = staff.add_subparsers(dest="staff_command", required=True)
    staff_commands.add_parser("tickets", help="list open tickets")
    one = staff_commands.add_parser("ticket", help="show one ticket")
    one.add_argument("ticket_id")
    reply = staff_commands.add_parser("reply", help="reply to a ticket")
    reply.add_argument("ticket_id")
    reply.add_argument("text")
    status = staff_commands.add_parser("status", help="change a ticket's status")
    status.add_argument("ticket_id")
    status.add_argument("status")
    approve = staff_commands.add_parser("approve", help="approve a refund ticket")
    approve.add_argument("ticket_id")
    reject = staff_commands.add_parser("reject", help="reject a refund ticket")
    reject.add_argument("ticket_id")
    reject.add_argument("reason")
    args = parser.parse_args(argv)

    if args.command == "chat":
        chat()
    elif args.command == "rebuild-index":
        rebuild_index()
    elif args.command == "logs":
        show_logs(args.last)
    elif args.command == "staff":
        if args.staff_command == "tickets":
            staff_tickets()
        elif args.staff_command == "ticket":
            staff_ticket(args.ticket_id)
        elif args.staff_command == "reply":
            staff_reply(args.ticket_id, args.text)
        elif args.staff_command == "status":
            staff_status(args.ticket_id, args.status)
        elif args.staff_command == "approve":
            staff_approve(args.ticket_id)
        elif args.staff_command == "reject":
            staff_reject(args.ticket_id, args.reason)


if __name__ == "__main__":
    main()
