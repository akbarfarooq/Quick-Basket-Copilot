"""Persistent session, rate-limit, chat-history, and log stores.

Provides matching in-memory implementations (for offline pytest) and Neon
Postgres implementations (activated when DATABASE_URL is configured).
Raw session tokens are never stored in the database — only SHA-256 hashes.
"""

from __future__ import annotations

import hashlib
import json
import time
from collections import deque
from datetime import datetime, timedelta, timezone
from typing import Any

from copilot.db import connect_pg

_WINDOW_SECONDS = 600
_WRONG_TRIES = 5
_SESSION_DAYS = 7
_TITLE_MAX = 60


def hash_token(token: str) -> str:
    """Return SHA-256 hex hash of a bearer token (never store raw tokens)."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _make_title(text: str) -> str:
    """Derive a concise thread title from the customer's first message."""
    cleaned = " ".join(text.strip().split())
    if not cleaned:
        return "New chat"
    if len(cleaned) <= _TITLE_MAX:
        return cleaned
    return f"{cleaned[: _TITLE_MAX - 1].rstrip()}…"


# ---------------------------------------------------------------------------
# Sessions
# ---------------------------------------------------------------------------


class MemorySessionStore:
    """In-memory session store used when DATABASE_URL is not configured."""

    def __init__(self) -> None:
        self._sessions: dict[str, str] = {}

    def create(self, token: str, customer_id: str) -> None:
        self._sessions[hash_token(token)] = customer_id

    def get_customer(self, token: str) -> str | None:
        return self._sessions.get(hash_token(token))

    def delete(self, token: str) -> None:
        self._sessions.pop(hash_token(token), None)


class PgSessionStore:
    """Neon Postgres session store storing only SHA-256 token hashes."""

    def __init__(self, database_url: str, ttl_days: int = _SESSION_DAYS) -> None:
        self._database_url = database_url
        self._ttl_days = ttl_days

    def create(self, token: str, customer_id: str) -> None:
        expires_at = datetime.now(timezone.utc) + timedelta(days=self._ttl_days)
        with connect_pg(self._database_url) as conn:
            conn.execute(
                """
                INSERT INTO auth_sessions (token_hash, customer_id, expires_at)
                VALUES (%s, %s, %s)
                ON CONFLICT (token_hash)
                DO UPDATE SET customer_id = EXCLUDED.customer_id,
                              expires_at = EXCLUDED.expires_at
                """,
                (hash_token(token), customer_id, expires_at),
            )

    def get_customer(self, token: str) -> str | None:
        with connect_pg(self._database_url) as conn:
            row = conn.execute(
                """
                SELECT customer_id
                FROM auth_sessions
                WHERE token_hash = %s AND expires_at > NOW()
                """,
                (hash_token(token),),
            ).fetchone()
        return row["customer_id"] if row is not None else None

    def delete(self, token: str) -> None:
        with connect_pg(self._database_url) as conn:
            conn.execute(
                "DELETE FROM auth_sessions WHERE token_hash = %s",
                (hash_token(token),),
            )


# ---------------------------------------------------------------------------
# Rate limits (G15 chat messages, G16 failed logins)
# ---------------------------------------------------------------------------


class MemoryRateLimitStore:
    """In-memory sliding-window counters for offline tests."""

    def __init__(
        self,
        max_messages: int = 20,
        window_seconds: int = _WINDOW_SECONDS,
        max_wrong_logins: int = _WRONG_TRIES,
        now_fn: Any = None,
    ) -> None:
        self._max_messages = max_messages
        self._window_seconds = window_seconds
        self._max_wrong_logins = max_wrong_logins
        self._now_fn = now_fn if now_fn is not None else time.monotonic
        self._message_times: dict[str, deque[float]] = {}
        self._failed_logins: dict[str, deque[float]] = {}

    def _prune(self, bucket: deque[float], now: float) -> None:
        while bucket and now - bucket[0] > self._window_seconds:
            bucket.popleft()

    def is_login_locked(self, customer_id: str) -> bool:
        now = self._now_fn()
        tries = self._failed_logins.setdefault(customer_id, deque())
        self._prune(tries, now)
        return len(tries) >= self._max_wrong_logins

    def record_failed_login(self, customer_id: str) -> None:
        self._failed_logins.setdefault(customer_id, deque()).append(self._now_fn())

    def clear_failed_logins(self, customer_id: str) -> None:
        self._failed_logins.pop(customer_id, None)

    def allow_message(self, customer_id: str) -> bool:
        now = self._now_fn()
        times = self._message_times.setdefault(customer_id, deque())
        self._prune(times, now)
        if len(times) >= self._max_messages:
            return False
        times.append(now)
        return True


class PgRateLimitStore:
    """Neon Postgres sliding-window counters shared across serverless instances."""

    def __init__(
        self,
        database_url: str,
        max_messages: int = 20,
        window_seconds: int = _WINDOW_SECONDS,
        max_wrong_logins: int = _WRONG_TRIES,
    ) -> None:
        self._database_url = database_url
        self._max_messages = max_messages
        self._window_seconds = window_seconds
        self._max_wrong_logins = max_wrong_logins

    def is_login_locked(self, customer_id: str) -> bool:
        cutoff = datetime.now(timezone.utc) - timedelta(seconds=self._window_seconds)
        with connect_pg(self._database_url) as conn:
            conn.execute(
                "DELETE FROM login_attempts WHERE customer_id = %s AND attempted_at < %s",
                (customer_id, cutoff),
            )
            row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM login_attempts WHERE customer_id = %s",
                (customer_id,),
            ).fetchone()
        return int(row["cnt"] if row else 0) >= self._max_wrong_logins

    def record_failed_login(self, customer_id: str) -> None:
        with connect_pg(self._database_url) as conn:
            conn.execute(
                "INSERT INTO login_attempts (customer_id) VALUES (%s)",
                (customer_id,),
            )

    def clear_failed_logins(self, customer_id: str) -> None:
        with connect_pg(self._database_url) as conn:
            conn.execute(
                "DELETE FROM login_attempts WHERE customer_id = %s",
                (customer_id,),
            )

    def allow_message(self, customer_id: str) -> bool:
        cutoff = datetime.now(timezone.utc) - timedelta(seconds=self._window_seconds)
        with connect_pg(self._database_url) as conn:
            conn.execute(
                "DELETE FROM message_rate_events WHERE customer_id = %s AND sent_at < %s",
                (customer_id, cutoff),
            )
            row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM message_rate_events WHERE customer_id = %s",
                (customer_id,),
            ).fetchone()
            if int(row["cnt"] if row else 0) >= self._max_messages:
                return False
            conn.execute(
                "INSERT INTO message_rate_events (customer_id) VALUES (%s)",
                (customer_id,),
            )
        return True


# ---------------------------------------------------------------------------
# Chat history (scoped strictly to customer_id)
# ---------------------------------------------------------------------------


class MemoryChatHistoryStore:
    """In-memory chat history used when DATABASE_URL is not configured."""

    def __init__(self) -> None:
        self._threads: dict[str, dict[str, Any]] = {}
        self._messages: dict[str, list[dict[str, Any]]] = {}

    def assert_owner(self, customer_id: str, chat_id: str) -> None:
        existing = self._threads.get(chat_id)
        if existing is not None and existing["customer_id"] != customer_id:
            raise PermissionError("Chat thread belongs to another customer.")

    def record_turn(
        self,
        customer_id: str,
        chat_id: str,
        user_message: str,
        reply: str,
        sources: list[str],
        ticket: dict[str, str] | None,
    ) -> None:
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        existing = self._threads.get(chat_id)
        if existing is not None and existing["customer_id"] != customer_id:
            raise PermissionError("Chat thread belongs to another customer.")
        if existing is None:
            self._threads[chat_id] = {
                "chat_id": chat_id,
                "customer_id": customer_id,
                "title": _make_title(user_message),
                "updated_at": now,
            }
            self._messages[chat_id] = []
        else:
            existing["updated_at"] = now

        bucket = self._messages[chat_id]
        bucket.append(
            {
                "id": f"{chat_id}-{len(bucket) + 1}",
                "role": "customer",
                "content": user_message,
                "sources": [],
                "ticket": None,
                "created_at": now,
            }
        )
        bucket.append(
            {
                "id": f"{chat_id}-{len(bucket) + 1}",
                "role": "assistant",
                "content": reply,
                "sources": list(sources),
                "ticket": dict(ticket) if ticket is not None else None,
                "created_at": now,
            }
        )

    def list_chats(self, customer_id: str) -> list[dict[str, Any]]:
        mine = [
            {
                "chat_id": thread["chat_id"],
                "title": thread["title"],
                "updated_at": thread["updated_at"],
            }
            for thread in self._threads.values()
            if thread["customer_id"] == customer_id
        ]
        mine.sort(key=lambda item: item["updated_at"], reverse=True)
        return mine

    def get_messages(
        self, customer_id: str, chat_id: str
    ) -> list[dict[str, Any]] | None:
        thread = self._threads.get(chat_id)
        if thread is None or thread["customer_id"] != customer_id:
            return None
        return [dict(item) for item in self._messages.get(chat_id, [])]


class PgChatHistoryStore:
    """Neon Postgres chat history scoped strictly to customer_id."""

    def __init__(self, database_url: str) -> None:
        self._database_url = database_url

    def assert_owner(self, customer_id: str, chat_id: str) -> None:
        with connect_pg(self._database_url) as conn:
            owner = conn.execute(
                "SELECT customer_id FROM chat_threads WHERE chat_id = %s",
                (chat_id,),
            ).fetchone()
        if owner is not None and owner["customer_id"] != customer_id:
            raise PermissionError("Chat thread belongs to another customer.")

    def record_turn(
        self,
        customer_id: str,
        chat_id: str,
        user_message: str,
        reply: str,
        sources: list[str],
        ticket: dict[str, str] | None,
    ) -> None:
        title = _make_title(user_message)
        with connect_pg(self._database_url) as conn:
            owner = conn.execute(
                "SELECT customer_id FROM chat_threads WHERE chat_id = %s",
                (chat_id,),
            ).fetchone()
            if owner is not None and owner["customer_id"] != customer_id:
                raise PermissionError("Chat thread belongs to another customer.")
            if owner is None:
                conn.execute(
                    """
                    INSERT INTO chat_threads (chat_id, customer_id, title)
                    VALUES (%s, %s, %s)
                    """,
                    (chat_id, customer_id, title),
                )
            else:
                conn.execute(
                    "UPDATE chat_threads SET updated_at = NOW() WHERE chat_id = %s",
                    (chat_id,),
                )
            conn.execute(
                """
                INSERT INTO chat_messages (chat_id, customer_id, role, content, sources, ticket)
                VALUES (%s, %s, 'customer', %s, '[]'::jsonb, NULL)
                """,
                (chat_id, customer_id, user_message),
            )
            conn.execute(
                """
                INSERT INTO chat_messages (chat_id, customer_id, role, content, sources, ticket)
                VALUES (%s, %s, 'assistant', %s, %s::jsonb, %s::jsonb)
                """,
                (
                    chat_id,
                    customer_id,
                    reply,
                    json.dumps(sources, ensure_ascii=False),
                    json.dumps(ticket, ensure_ascii=False) if ticket is not None else None,
                ),
            )

    def list_chats(self, customer_id: str) -> list[dict[str, Any]]:
        with connect_pg(self._database_url) as conn:
            rows = conn.execute(
                """
                SELECT chat_id, title, updated_at
                FROM chat_threads
                WHERE customer_id = %s
                ORDER BY updated_at DESC
                LIMIT 30
                """,
                (customer_id,),
            ).fetchall()
        return [
            {
                "chat_id": row["chat_id"],
                "title": row["title"],
                "updated_at": row["updated_at"].isoformat(),
            }
            for row in rows
        ]

    def get_messages(
        self, customer_id: str, chat_id: str
    ) -> list[dict[str, Any]] | None:
        with connect_pg(self._database_url) as conn:
            owner = conn.execute(
                "SELECT customer_id FROM chat_threads WHERE chat_id = %s",
                (chat_id,),
            ).fetchone()
            if owner is None or owner["customer_id"] != customer_id:
                return None
            rows = conn.execute(
                """
                SELECT id, role, content, sources, ticket, created_at
                FROM chat_messages
                WHERE chat_id = %s AND customer_id = %s
                ORDER BY id ASC
                """,
                (chat_id, customer_id),
            ).fetchall()
        return [
            {
                "id": str(row["id"]),
                "role": row["role"],
                "content": row["content"],
                "sources": list(row["sources"] or []),
                "ticket": dict(row["ticket"]) if row["ticket"] else None,
                "created_at": row["created_at"].isoformat(),
            }
            for row in rows
        ]


# ---------------------------------------------------------------------------
# Audit log sink (already masked by copilot.logs.log_event)
# ---------------------------------------------------------------------------


def write_pg_log(database_url: str, entry: dict[str, Any]) -> None:
    """Persist one already-masked log entry to Neon Postgres app_logs table."""
    payload = {
        key: value
        for key, value in entry.items()
        if key not in ("time", "level", "event", "customer_id")
    }
    try:
        with connect_pg(database_url) as conn:
            conn.execute(
                """
                INSERT INTO app_logs (time, level, event, customer_id, payload)
                VALUES (%s, %s, %s, %s, %s::jsonb)
                """,
                (
                    entry.get("time", ""),
                    entry.get("level", "INFO"),
                    entry.get("event", ""),
                    entry.get("customer_id"),
                    json.dumps(payload, ensure_ascii=False),
                ),
            )
    except Exception:
        # Logging must never break customer requests.
        return
