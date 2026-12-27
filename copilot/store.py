"""The QuickBasket store: orders, products, refunds and tickets.

Every money rule is checked here in plain Python, never only in a prompt.
No model is created or called in this file.
"""

from __future__ import annotations

import json
import re
import sqlite3
from datetime import date
from pathlib import Path
from typing import Any

from copilot.config import store_today
from copilot.safety import mask_pii

_REASONS = frozenset(
    {"damaged", "wrong_item", "missing", "expired", "not_working", "changed_mind"}
)
_REASON_CATEGORIES: dict[str, frozenset[str]] = {
    "damaged": frozenset({"fresh", "grocery", "household", "electronics"}),
    "wrong_item": frozenset({"fresh", "grocery", "household", "electronics"}),
    "missing": frozenset({"fresh", "grocery", "household", "electronics"}),
    "expired": frozenset({"fresh", "grocery"}),
    "not_working": frozenset({"electronics"}),
    "changed_mind": frozenset({"grocery", "household"}),
}
_CATEGORIES = frozenset(
    {
        "order_status",
        "refund",
        "delivery_problem",
        "product_question",
        "complaint",
        "other",
    }
)
_PRIORITIES = frozenset({"low", "normal", "high", "urgent"})


def normalize_order_id(text: str) -> str | None:
    """Turn a customer-typed order ID into QB-1001, or return None.

    Accepts qb1001, QB 1001 and #qb-1001 (any capitals). The whole text must
    be the ID; spaces around it are ignored.
    """
    match = re.match(r"^#?QB[ -]?([0-9]{4})$", text.strip(), re.IGNORECASE)
    if match is None:
        return None
    return f"QB-{match.group(1)}"


def _mask_phone(phone: str) -> str:
    """Show only the first 4 and last 2 digits of a phone number (R3)."""
    digits = re.sub(r"\D", "", phone)
    if len(digits) < 6:
        return "[PHONE]"
    return f"{digits[:4]}-{'*' * (len(digits) - 6)}{digits[-2:]}"


def _normalize_reason(reason: str) -> str | None:
    """Turn 'Wrong item' or 'wrong-item' into wrong_item, or return None."""
    cleaned = reason.strip().lower().replace(" ", "_").replace("-", "_")
    cleaned = re.sub(r"_+", "_", cleaned)
    if cleaned in _REASONS:
        return cleaned
    return None


class Store:
    """One QuickBasket store with its own orders, tickets and refunds (R18)."""

    def __init__(
        self,
        data_dir: str | Path = "data",
        today: str | None = None,
        db_path: str | Path | None = None,
        database_url: str | None = None,
    ) -> None:
        """Load the given data; with db_path or database_url, persist refunds/tickets."""
        data_path = Path(data_dir)
        self.today: date = date.fromisoformat(today if today is not None else store_today())
        orders: list[dict[str, Any]] = json.loads(
            (data_path / "orders.json").read_text(encoding="utf-8")
        )
        products: list[dict[str, Any]] = json.loads(
            (data_path / "products.json").read_text(encoding="utf-8")
        )
        self._orders: dict[str, dict[str, Any]] = {
            order["order_id"]: order for order in orders
        }
        self._products: list[dict[str, Any]] = products
        self._products_by_sku: dict[str, dict[str, Any]] = {
            product["sku"]: product for product in products
        }
        self._tickets: list[dict[str, Any]] = []
        self._refunds: list[dict[str, Any]] = []
        self._refunded_lines: set[tuple[str, str]] = set()
        self._next_refund = 1
        self._next_ticket = 1
        self._db: sqlite3.Connection | None = None
        self._database_url: str | None = database_url.strip() if database_url else None
        if self._database_url:
            self._load_saved_pg()
        elif db_path is not None:
            path = str(db_path)
            if path != ":memory:":
                Path(path).parent.mkdir(parents=True, exist_ok=True)
            self._db = sqlite3.connect(path, check_same_thread=False, timeout=10)
            self._db.row_factory = sqlite3.Row
            self._db.executescript(
                """
                CREATE TABLE IF NOT EXISTS refunds (
                    refund_id TEXT PRIMARY KEY,
                    order_id TEXT NOT NULL,
                    sku TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    amount INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS phase1_tickets (
                    ticket_id TEXT PRIMARY KEY,
                    summary TEXT NOT NULL,
                    category TEXT NOT NULL,
                    priority TEXT NOT NULL,
                    order_id TEXT
                );
                """
            )
            self._db.commit()
            self._load_saved()

    def _load_saved_pg(self) -> None:
        """Load saved refunds and Phase 1 tickets from Neon Postgres."""
        if not self._database_url:
            return
        from copilot.db import connect_pg

        with connect_pg(self._database_url) as conn:
            for row in conn.execute(
                "SELECT refund_id, order_id, sku, reason, amount "
                "FROM refunds ORDER BY refund_id"
            ).fetchall():
                refund = dict(row)
                self._refunds.append(refund)
                self._refunded_lines.add((refund["order_id"], refund["sku"]))
                number = int(str(refund["refund_id"]).split("-")[-1])
                self._next_refund = max(self._next_refund, number + 1)
            for row in conn.execute(
                "SELECT ticket_id, summary, category, priority, order_id "
                "FROM phase1_tickets ORDER BY ticket_id"
            ).fetchall():
                ticket = dict(row)
                self._tickets.append(ticket)
                number = int(str(ticket["ticket_id"]).split("-")[-1])
                self._next_ticket = max(self._next_ticket, number + 1)

    def _load_saved(self) -> None:
        """Load the saved refunds and Phase 1 tickets, and the next numbers (X3)."""
        if self._db is None:
            return
        for row in self._db.execute("SELECT * FROM refunds ORDER BY rowid"):
            refund = dict(row)
            self._refunds.append(refund)
            self._refunded_lines.add((refund["order_id"], refund["sku"]))
            number = int(str(refund["refund_id"]).split("-")[-1])
            self._next_refund = max(self._next_refund, number + 1)
        for row in self._db.execute("SELECT * FROM phase1_tickets ORDER BY rowid"):
            ticket = dict(row)
            self._tickets.append(ticket)
            number = int(str(ticket["ticket_id"]).split("-")[-1])
            self._next_ticket = max(self._next_ticket, number + 1)

    def get_order(self, order_id: str) -> dict[str, Any] | None:
        """Look up an order by any accepted ID form (R1 to R4)."""
        normalized = normalize_order_id(order_id)
        if normalized is None:
            return None
        order = self._orders.get(normalized)
        if order is None:
            return None
        return {
            "order_id": order["order_id"],
            "customer_name": order["customer_name"],
            "phone": _mask_phone(order["phone"]),
            "area": order["area"],
            "note": mask_pii(order["note"]),
            "status": order["status"],
            "placed_on": order["placed_on"],
            "delivered_on": order["delivered_on"],
            "items": [self._item_line(item) for item in order["items"]],
            "delivery_fee": order["delivery_fee"],
            "total": order["total"],
        }

    def _item_line(self, item: dict[str, Any]) -> dict[str, Any]:
        """Add the product name, category and line total to one order item."""
        product = self._products_by_sku.get(item["sku"], {})
        return {
            "sku": item["sku"],
            "name": product.get("name", ""),
            "category": product.get("category", ""),
            "qty": item["qty"],
            "price": item["price"],
            "line_total": item["qty"] * item["price"],
        }

    def find_products(self, query: str) -> list[dict[str, Any]]:
        """Find up to 5 products by part of the name or the SKU (R6)."""
        text = query.strip().lower()
        if not text:
            return []
        found: list[dict[str, Any]] = []
        for product in self._products:
            if text in product["name"].lower() or text in product["sku"].lower():
                found.append(
                    {
                        "sku": product["sku"],
                        "name": product["name"],
                        "category": product["category"],
                        "price": product["price"],
                        "in_stock": product["in_stock"],
                    }
                )
                if len(found) == 5:
                    break
        return found

    def _check_refund_rules(
        self, order_id: str, sku: str, reason: str
    ) -> tuple[dict[str, Any] | None, dict[str, Any] | None, str]:
        """Check R7 to R13 in order. Return (order, line, message)."""
        order = self.get_order(order_id)
        if order is None:
            return None, None, "Order not found."
        if order["status"] != "delivered" or order["delivered_on"] is None:
            return None, None, "Only delivered orders can get a refund."
        wanted = sku.strip().lower()
        line = next(
            (item for item in order["items"] if item["sku"].lower() == wanted), None
        )
        if line is None:
            return None, None, "That item is not in this order."
        normalized = _normalize_reason(reason)
        if normalized is None:
            return None, None, "That refund reason is not allowed."
        if line["category"] not in _REASON_CATEGORIES[normalized]:
            return (
                None,
                None,
                f"Reason {normalized} does not fit {line['category']} items.",
            )
        days = (self.today - date.fromisoformat(order["delivered_on"])).days
        limit = 1 if line["category"] == "fresh" else 7
        if days > limit:
            return None, None, f"Too late: the limit is {limit} day(s) from delivery."
        if (order["order_id"], line["sku"]) in self._refunded_lines:
            return None, None, "This item line was already refunded."
        return order, line, "Eligible."

    def check_refund(self, order_id: str, sku: str, reason: str) -> dict[str, Any]:
        """Say whether one item line can be refunded, and how much (R7 to R13)."""
        _order, line, message = self._check_refund_rules(order_id, sku, reason)
        if line is None:
            return {"eligible": False, "amount": 0, "message": message}
        return {"eligible": True, "amount": line["line_total"], "message": message}

    def issue_refund(self, order_id: str, sku: str, reason: str) -> dict[str, Any]:
        """Pay a refund for one item line after checking every rule again (R14)."""
        order, line, message = self._check_refund_rules(order_id, sku, reason)
        if order is None or line is None:
            return {"ok": False, "error": message}
        refund_id = f"RF-{self._next_refund:04d}"
        self._next_refund += 1
        self._refunded_lines.add((order["order_id"], line["sku"]))
        self._refunds.append(
            {
                "refund_id": refund_id,
                "order_id": order["order_id"],
                "sku": line["sku"],
                "reason": _normalize_reason(reason) or reason,
                "amount": line["line_total"],
            }
        )
        stored_reason = _normalize_reason(reason) or reason
        if self._database_url:
            from copilot.db import connect_pg

            with connect_pg(self._database_url) as conn:
                conn.execute(
                    "INSERT INTO refunds (refund_id, order_id, sku, reason, amount) "
                    "VALUES (%s, %s, %s, %s, %s)",
                    (
                        refund_id,
                        order["order_id"],
                        line["sku"],
                        stored_reason,
                        line["line_total"],
                    ),
                )
        elif self._db is not None:
            self._db.execute(
                "INSERT INTO refunds (refund_id, order_id, sku, reason, amount) "
                "VALUES (?, ?, ?, ?, ?)",
                (
                    refund_id,
                    order["order_id"],
                    line["sku"],
                    stored_reason,
                    line["line_total"],
                ),
            )
            self._db.commit()
        return {"ok": True, "refund_id": refund_id, "amount": line["line_total"]}

    def create_ticket(
        self,
        summary: str,
        category: str,
        priority: str,
        order_id: str | None = None,
    ) -> dict[str, Any]:
        """Create a ticket for staff after checking its fields (R15 to R17)."""
        if not isinstance(summary, str) or not 1 <= len(summary) <= 200:
            return {"ok": False, "error": "Summary must be 1 to 200 characters."}
        if category not in _CATEGORIES:
            return {"ok": False, "error": "Unknown ticket category."}
        if priority not in _PRIORITIES:
            return {"ok": False, "error": "Unknown ticket priority."}
        canonical_order: str | None = None
        if order_id is not None and order_id.strip():
            canonical_order = normalize_order_id(order_id)
            if canonical_order is None or self.get_order(canonical_order) is None:
                return {"ok": False, "error": "Order not found."}
        ticket_id = f"T-{self._next_ticket:04d}"
        self._next_ticket += 1
        self._tickets.append(
            {
                "ticket_id": ticket_id,
                "summary": summary,
                "category": category,
                "priority": priority,
                "order_id": canonical_order,
            }
        )
        if self._database_url:
            from copilot.db import connect_pg

            with connect_pg(self._database_url) as conn:
                conn.execute(
                    "INSERT INTO phase1_tickets (ticket_id, summary, category, priority, "
                    "order_id) VALUES (%s, %s, %s, %s, %s)",
                    (ticket_id, summary, category, priority, canonical_order),
                )
        elif self._db is not None:
            self._db.execute(
                "INSERT INTO phase1_tickets (ticket_id, summary, category, priority, "
                "order_id) VALUES (?, ?, ?, ?, ?)",
                (ticket_id, summary, category, priority, canonical_order),
            )
            self._db.commit()
        return {"ok": True, "ticket_id": ticket_id}

    def list_tickets(self) -> list[dict[str, Any]]:
        """Return this store's tickets in creation order (R15 to R18)."""
        return [dict(ticket) for ticket in self._tickets]

    def list_refunds(self) -> list[dict[str, Any]]:
        """Return this store's refunds in creation order (R14, R18)."""
        return [dict(refund) for refund in self._refunds]
