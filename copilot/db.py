"""Neon Serverless Postgres setup, connection helpers, and schema seeding.

All tables use plain SQL so this module stays easy to inspect and audit.
When DATABASE_URL is unset, the rest of the app keeps using local SQLite or
in-memory fakes so offline tests never need Postgres or the network.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

load_dotenv(override=True)

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS customers (
    customer_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    phone TEXT NOT NULL,
    area TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS auth_sessions (
    token_hash TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL REFERENCES customers(customer_id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    expires_at TIMESTAMPTZ NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_auth_sessions_customer
    ON auth_sessions (customer_id);

CREATE TABLE IF NOT EXISTS login_attempts (
    id BIGSERIAL PRIMARY KEY,
    customer_id TEXT NOT NULL,
    attempted_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_login_attempts_customer_time
    ON login_attempts (customer_id, attempted_at);

CREATE TABLE IF NOT EXISTS message_rate_events (
    id BIGSERIAL PRIMARY KEY,
    customer_id TEXT NOT NULL,
    sent_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_message_rate_customer_time
    ON message_rate_events (customer_id, sent_at);

CREATE TABLE IF NOT EXISTS chat_threads (
    chat_id TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL REFERENCES customers(customer_id) ON DELETE CASCADE,
    title TEXT NOT NULL DEFAULT 'New chat',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_chat_threads_customer_updated
    ON chat_threads (customer_id, updated_at DESC);

CREATE TABLE IF NOT EXISTS chat_messages (
    id BIGSERIAL PRIMARY KEY,
    chat_id TEXT NOT NULL REFERENCES chat_threads(chat_id) ON DELETE CASCADE,
    customer_id TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('customer', 'assistant')),
    content TEXT NOT NULL,
    sources JSONB NOT NULL DEFAULT '[]'::jsonb,
    ticket JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_chat_messages_chat_id
    ON chat_messages (chat_id, id);

CREATE TABLE IF NOT EXISTS refunds (
    refund_id TEXT PRIMARY KEY,
    order_id TEXT NOT NULL,
    sku TEXT NOT NULL,
    reason TEXT NOT NULL,
    amount INTEGER NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS phase1_tickets (
    ticket_id TEXT PRIMARY KEY,
    summary TEXT NOT NULL,
    category TEXT NOT NULL,
    priority TEXT NOT NULL,
    order_id TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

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
);

CREATE INDEX IF NOT EXISTS idx_desk_tickets_customer
    ON desk_tickets (customer_id, ticket_id);

CREATE TABLE IF NOT EXISTS app_logs (
    id BIGSERIAL PRIMARY KEY,
    time TEXT NOT NULL,
    level TEXT NOT NULL,
    event TEXT NOT NULL,
    customer_id TEXT,
    payload JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_app_logs_time
    ON app_logs (created_at DESC);
"""


def get_database_url() -> str | None:
    """Return DATABASE_URL if configured, else None."""
    value = os.environ.get("DATABASE_URL", "").strip()
    return value or None


def normalize_postgres_url(url: str) -> str:
    """Ensure Neon SSL mode is set on standard postgres connection URLs."""
    cleaned = url.strip()
    if cleaned.startswith("postgres://"):
        cleaned = "postgresql://" + cleaned[len("postgres://") :]
    if "sslmode=" not in cleaned and "neon.tech" in cleaned:
        sep = "&" if "?" in cleaned else "?"
        cleaned = f"{cleaned}{sep}sslmode=require"
    return cleaned


def connect_pg(database_url: str) -> Any:
    """Open a psycopg3 connection tuned for Neon serverless/pooled Postgres."""
    import psycopg
    from psycopg.rows import dict_row

    return psycopg.connect(
        normalize_postgres_url(database_url),
        autocommit=True,
        prepare_threshold=None,
        row_factory=dict_row,
        connect_timeout=15,
    )


def create_pg_checkpointer(database_url: str) -> Any:
    """Build a LangGraph PostgresSaver backed by Neon Postgres."""
    from langgraph.checkpoint.postgres import PostgresSaver

    conn = connect_pg(database_url)
    return PostgresSaver(conn)


def init_schema(database_url: str) -> None:
    """Create all QuickBasket tables and LangGraph checkpoint tables."""
    with connect_pg(database_url) as conn:
        conn.execute(SCHEMA_SQL)
        from langgraph.checkpoint.postgres import PostgresSaver

        PostgresSaver(conn).setup()


def seed_customers(
    database_url: str, path: str | Path = "data/customers.json"
) -> int:
    """Seed customers from JSON into Neon Postgres (idempotent)."""
    records: list[dict[str, Any]] = json.loads(
        Path(path).read_text(encoding="utf-8")
    )
    with connect_pg(database_url) as conn:
        with conn.cursor() as cur:
            for item in records:
                cur.execute(
                    """
                    INSERT INTO customers (customer_id, name, phone, area)
                    VALUES (%s, %s, %s, %s)
                    ON CONFLICT (customer_id) DO NOTHING
                    """,
                    (
                        item["customer_id"],
                        item["name"],
                        item["phone"],
                        item.get("area", ""),
                    ),
                )
    return len(records)


def load_customers_pg(database_url: str) -> dict[str, dict[str, Any]]:
    """Load customers from Neon Postgres in {customer_id: dict} form."""
    with connect_pg(database_url) as conn:
        rows = conn.execute(
            "SELECT customer_id, name, phone, area FROM customers ORDER BY customer_id"
        ).fetchall()
    return {row["customer_id"]: dict(row) for row in rows}


def init_db(database_url: str | None = None) -> dict[str, int]:
    """Create schema, setup LangGraph checkpoints, and seed customers."""
    url = database_url or get_database_url()
    if not url:
        raise ValueError(
            "DATABASE_URL is missing. Set your Neon Postgres URL in .env."
        )
    init_schema(url)
    count = seed_customers(url)
    return {"customers_seeded": count}


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "init"
    if cmd in ("init", "seed"):
        result = init_db()
        print(f"Neon DB ready. Customers processed: {result['customers_seeded']}")
    else:
        print(f"Unknown command: {cmd}. Use: uv run python -m copilot.db init")
        raise SystemExit(1)
