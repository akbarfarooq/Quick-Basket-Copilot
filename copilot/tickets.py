"""Feature 6: the QuickBasket ticket desk and handover (T1 to T13).

Tickets are saved in SQLite, so a restart loses nothing. This file is plain
Python: no model is created or called here. Triage is done by the caller with
the model it already has, and the staff terminal logs the staff events.

The desk and the Store may share one database file: the desk uses its own
``desk_tickets`` table, so the two numberings never touch.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

from copilot.safety import mask_pii
from copilot.store import normalize_order_id
from copilot.triage import (
    CATEGORIES,
    LEGAL_WORDS,
    PRIORITIES,
    PRIORITY_ORDER,
    SAFETY_WORDS,
    has_word,
    higher_priority,
)

REASONS: dict[str, str] = {
    "not_found": "normal",
    "asked_for_human": "normal",
    "refund_review": "high",
    "safety": "urgent",
    "legal": "high",
    "chat_flagged": "high",
    "tool_error": "normal",
}

STATUSES: tuple[str, ...] = (
    "open",
    "in_progress",
    "waiting_on_customer",
    "resolved",
    "closed",
)

MOVES: dict[str, tuple[str, ...]] = {
    "open": ("in_progress", "waiting_on_customer", "resolved"),
    "in_progress": ("waiting_on_customer", "resolved"),
    "waiting_on_customer": ("in_progress", "resolved"),
    "resolved": ("closed", "in_progress"),
    "closed": (),
}

# The customer sees only these fields (T10).
CUSTOMER_FIELDS: tuple[str, ...] = (
    "ticket_id",
    "status",
    "summary",
    "order_id",
    "staff_reply",
)

# T5: asking for a person. Matched as whole words, any capitals.
HANDOVER_PHRASES: tuple[str, ...] = (
    "human",
    "real person",
    "talk to someone",
    "talk to a person",
    "customer care",
    "manager",
    "agent se baat",
    "insaan se baat",
    "kisi se baat",
    "banday se baat",
)

_SUMMARY_MAX = 200
_CHAT_SUMMARY_MAX = 500
_TABLE = """
CREATE TABLE IF NOT EXISTS desk_tickets (
    ticket_id TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL,
    order_id TEXT,
    category TEXT NOT NULL,
    priority TEXT NOT NULL,
    status TEXT NOT NULL,
    reason TEXT NOT NULL,
    summary TEXT NOT NULL,
    chat_summary TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    staff_reply TEXT NOT NULL DEFAULT '',
    internal_note TEXT NOT NULL DEFAULT '',
    sku TEXT,
    amount INTEGER,
    refund_reason TEXT
)
"""


def _now() -> str:
    """The current time as an ISO text; tests replace it with a fixed clock."""
    return datetime.now().isoformat(timespec="seconds")


def detect_handover(text: str) -> str | None:
    """Decide if a message needs our team: safety, legal, or a person (T5).

    The order is safety first, then legal, then asked for a person; the first
    match wins. Whole words only, any capitals, extra spaces ignored.
    """
    if any(has_word(text, word) for word in SAFETY_WORDS):
        return "safety"
    if any(has_word(text, word) for word in LEGAL_WORDS):
        return "legal"
    if any(has_word(text, phrase) for phrase in HANDOVER_PHRASES):
        return "asked_for_human"
    return None


class TicketDesk:
    """Tickets saved in one SQLite file (or in memory for tests) (T1)."""

    def __init__(
        self, db_path: str = ":memory:", database_url: str | None = None
    ) -> None:
        """Open SQLite or Neon Postgres and ensure desk_tickets exists (T1)."""
        self._db_path = str(db_path)
        self._database_url = database_url.strip() if database_url else None
        self._conn: sqlite3.Connection | None = None
        if not self._database_url:
            if self._db_path != ":memory:":
                Path(self._db_path).parent.mkdir(parents=True, exist_ok=True)
            self._conn = sqlite3.connect(
                self._db_path,
                check_same_thread=False,
                timeout=10,
            )
            self._conn.row_factory = sqlite3.Row
            self._conn.execute(_TABLE)
            self._conn.commit()

    def _fetchall(self, sql: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
        if self._database_url:
            from copilot.db import connect_pg

            with connect_pg(self._database_url) as conn:
                rows = conn.execute(sql.replace("?", "%s"), params).fetchall()
            return [dict(row) for row in rows]
        assert self._conn is not None
        return [dict(row) for row in self._conn.execute(sql, params).fetchall()]

    def _fetchone(self, sql: str, params: tuple[Any, ...] = ()) -> dict[str, Any] | None:
        if self._database_url:
            from copilot.db import connect_pg

            with connect_pg(self._database_url) as conn:
                row = conn.execute(sql.replace("?", "%s"), params).fetchone()
            return dict(row) if row is not None else None
        assert self._conn is not None
        row = self._conn.execute(sql, params).fetchone()
        return dict(row) if row is not None else None

    def _execute(self, sql: str, params: tuple[Any, ...] = ()) -> None:
        if self._database_url:
            from copilot.db import connect_pg

            with connect_pg(self._database_url) as conn:
                conn.execute(sql.replace("?", "%s"), params)
            return
        assert self._conn is not None
        self._conn.execute(sql, params)
        self._conn.commit()

    def close(self) -> None:
        """Close the database connection."""
        if self._conn is not None:
            self._conn.close()

    # ------------------------------------------------------------------
    # Reading and writing one ticket
    # ------------------------------------------------------------------

    def _next_ticket_id(self) -> str:
        """One more than the highest saved number, so a restart continues."""
        row = self._fetchone(
            "SELECT MAX(CAST(SUBSTR(ticket_id, 3) AS INTEGER)) AS top FROM desk_tickets"
        )
        top = row["top"] if row is not None and row["top"] is not None else 0
        return f"T-{top + 1:04d}"

    def _active_ticket(
        self, customer_id: str, order_id: str | None, reason: str
    ) -> dict[str, Any] | None:
        """The T7 active ticket for this order, or for this reason without one."""
        rows = self._fetchall(
            "SELECT * FROM desk_tickets WHERE customer_id = ? "
            "AND status NOT IN ('resolved', 'closed') ORDER BY ticket_id",
            (customer_id,),
        )
        for ticket in rows:
            if order_id is not None and ticket["order_id"] == order_id:
                return ticket
            if (
                order_id is None
                and ticket["order_id"] is None
                and ticket["reason"] == reason
            ):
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
        """Create a ticket, or add a note to the active one (T2, T4, T7)."""
        if reason not in REASONS:
            return {"ok": False, "error": "Unknown ticket reason."}
        if not isinstance(summary, str) or not 1 <= len(summary) <= _SUMMARY_MAX:
            return {"ok": False, "error": "Summary must be 1 to 200 characters."}
        if category not in CATEGORIES:
            return {"ok": False, "error": "Unknown ticket category."}
        if priority is not None and priority not in PRIORITIES:
            return {"ok": False, "error": "Unknown ticket priority."}

        canonical_order: str | None = None
        if order_id is not None and str(order_id).strip():
            canonical_order = normalize_order_id(str(order_id))
            if canonical_order is None:
                return {"ok": False, "error": "Unknown order ID."}

        existing = self._active_ticket(customer_id, canonical_order, reason)
        if existing is not None:
            self.add_note(existing["ticket_id"], summary)
            return {
                "ok": True,
                "ticket_id": existing["ticket_id"],
                "status": existing["status"],
                "existing": True,
            }

        ticket_id = self._next_ticket_id()
        now = _now()
        stored_priority = higher_priority(
            REASONS[reason], priority if priority is not None else REASONS[reason]
        )
        refund_data = refund or {}
        self._execute(
            "INSERT INTO desk_tickets (ticket_id, customer_id, order_id, category, "
            "priority, status, reason, summary, chat_summary, created_at, updated_at, "
            "staff_reply, internal_note, sku, amount, refund_reason) "
            "VALUES (?, ?, ?, ?, ?, 'open', ?, ?, ?, ?, ?, '', '', ?, ?, ?)",
            (
                ticket_id,
                customer_id,
                canonical_order,
                category,
                stored_priority,
                reason,
                mask_pii(summary),
                mask_pii(chat_summary)[:_CHAT_SUMMARY_MAX],
                now,
                now,
                refund_data.get("sku"),
                refund_data.get("amount"),
                refund_data.get("refund_reason"),
            ),
        )
        return {
            "ok": True,
            "ticket_id": ticket_id,
            "status": "open",
            "existing": False,
        }

    def get(self, ticket_id: str) -> dict[str, Any] | None:
        """Every field of one ticket, or None (T2)."""
        return self._fetchone(
            "SELECT * FROM desk_tickets WHERE ticket_id = ?", (ticket_id,)
        )

    def for_customer(self, customer_id: str) -> list[dict[str, Any]]:
        """Only this customer's tickets, with only the T10 fields."""
        rows = self._fetchall(
            "SELECT * FROM desk_tickets WHERE customer_id = ? ORDER BY ticket_id",
            (customer_id,),
        )
        return [{field: row[field] for field in CUSTOMER_FIELDS} for row in rows]

    def open_tickets(self) -> list[dict[str, Any]]:
        """Tickets not resolved or closed: urgent first, then oldest first (T11)."""
        tickets = self._fetchall(
            "SELECT * FROM desk_tickets WHERE status NOT IN ('resolved', 'closed')"
        )
        tickets.sort(
            key=lambda ticket: (
                -PRIORITY_ORDER.get(ticket["priority"], 0),
                ticket["created_at"],
                ticket["ticket_id"],
            )
        )
        return tickets

    def set_status(self, ticket_id: str, status: str) -> dict[str, Any]:
        """Change a status only along the T3 moves."""
        ticket = self.get(ticket_id)
        if ticket is None:
            return {"ok": False, "error": "Unknown ticket."}
        if status not in STATUSES:
            return {"ok": False, "error": "Unknown ticket status."}
        if status not in MOVES[ticket["status"]]:
            return {
                "ok": False,
                "error": f"A {ticket['status']} ticket cannot become {status}.",
            }
        self._execute(
            "UPDATE desk_tickets SET status = ?, updated_at = ? WHERE ticket_id = ?",
            (status, _now(), ticket_id),
        )
        return {"ok": True}

    def reply(self, ticket_id: str, text: str) -> dict[str, Any]:
        """Save a staff reply; the ticket waits for the customer (T11)."""
        ticket = self.get(ticket_id)
        if ticket is None:
            return {"ok": False, "error": "Unknown ticket."}
        if not isinstance(text, str) or not text.strip():
            return {"ok": False, "error": "The reply is empty."}
        if "waiting_on_customer" not in MOVES[ticket["status"]]:
            return {
                "ok": False,
                "error": f"A {ticket['status']} ticket cannot get a reply.",
            }
        self._execute(
            "UPDATE desk_tickets SET staff_reply = ?, status = 'waiting_on_customer', "
            "updated_at = ? WHERE ticket_id = ?",
            (mask_pii(text), _now(), ticket_id),
        )
        return {"ok": True}

    def add_note(self, ticket_id: str, text: str) -> dict[str, Any]:
        """Add one line to the internal note (T7)."""
        ticket = self.get(ticket_id)
        if ticket is None:
            return {"ok": False, "error": "Unknown ticket."}
        note = f"{ticket['internal_note']}\n{mask_pii(str(text))}".strip()
        self._execute(
            "UPDATE desk_tickets SET internal_note = ?, updated_at = ? WHERE ticket_id = ?",
            (note, _now(), ticket_id),
        )
        return {"ok": True}


def approve_refund_ticket(
    desk: TicketDesk, store: Any, ticket_id: str
) -> dict[str, Any]:
    """Pay a refund ticket only after the Store checks every rule again (T11)."""
    ticket = desk.get(ticket_id)
    if ticket is None:
        return {"ok": False, "error": "Unknown ticket."}
    if ticket.get("sku") is None or ticket.get("amount") is None:
        return {"ok": False, "error": "This is not a refund ticket."}
    if ticket["status"] in ("resolved", "closed"):
        return {"ok": False, "error": "This ticket is already finished."}
    paid = store.issue_refund(
        ticket["order_id"], ticket["sku"], ticket.get("refund_reason") or "damaged"
    )
    if not paid.get("ok"):
        return {"ok": False, "error": paid.get("error", "The refund was refused.")}
    desk.set_status(ticket_id, "resolved")
    return {"ok": True, "refund_id": paid["refund_id"], "amount": paid["amount"]}


def reject_refund_ticket(
    desk: TicketDesk, ticket_id: str, reason: str
) -> dict[str, Any]:
    """Refuse a refund ticket: the reason is the staff reply, the ticket resolved."""
    ticket = desk.get(ticket_id)
    if ticket is None:
        return {"ok": False, "error": "Unknown ticket."}
    if ticket.get("sku") is None or ticket.get("amount") is None:
        return {"ok": False, "error": "This is not a refund ticket."}
    if not isinstance(reason, str) or not reason.strip():
        return {"ok": False, "error": "A reason is needed to reject."}
    replied = desk.reply(ticket_id, reason)
    if not replied.get("ok"):
        return replied
    return desk.set_status(ticket_id, "resolved")
