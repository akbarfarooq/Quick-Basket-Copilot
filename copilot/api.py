"""Feature 5: the QuickBasket customer backend (A1, A2, A8, A10, A12).

A FastAPI app around the customer assistant: login with a customer ID and the
last 4 phone digits, random bearer session token (only SHA-256 hash stored in
Neon Postgres), chat, chat history, my tickets, logout, and health.

When DATABASE_URL is set (and no offline test fakes are injected), sessions,
rate limits, chat threads/messages, LangGraph checkpoints, tickets, refunds,
and masked audit logs persist in Neon Serverless Postgres.
"""

from __future__ import annotations

import os
import re
import secrets
import time
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from copilot.customer_agent import (
    _normalize_id,
    build_customer_agent,
    chat_once,
    check_login,
    handover_ticket,
    load_customers,
)
from copilot.logs import log_event
from copilot.pg_state import (
    MemoryChatHistoryStore,
    MemoryRateLimitStore,
    MemorySessionStore,
    PgChatHistoryStore,
    PgRateLimitStore,
    PgSessionStore,
)
from copilot.store import Store
from copilot.tickets import detect_handover

WRONG_LOGIN = "Wrong customer ID or digits."
NOT_LOGGED_IN = "Please log in first."
WEB_DIR = Path(__file__).resolve().parents[1] / "web"
_VALID_ID = re.compile(r"^C-\d+$")


class LoginBody(BaseModel):
    """The login form: customer ID and the last 4 phone digits."""

    customer_id: str
    last4: str


class ChatBody(BaseModel):
    """One chat message."""

    chat_id: str
    message: str


def _new_token() -> str:
    """A long random token, never built from the customer ID or phone (A2)."""
    while True:
        token = secrets.token_urlsafe(32)
        if not token.startswith(("C-101", "4567")):
            return token


def _token_from(authorization: str | None) -> str | None:
    """The bearer token of an Authorization header, or None."""
    if not authorization:
        return None
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        return None
    return token.strip()


def _default_db_path() -> str | None:
    """Return a writable SQLite path when Neon Postgres is not used."""
    configured = os.environ.get("DB_PATH", "").strip()
    if os.environ.get("VERCEL") and (not configured or not configured.startswith("/")):
        return "/tmp/quickbasket.db"
    return configured or None


def _default_search() -> Any:
    """The real help search from the settings (Feature 4)."""
    from copilot.config import get_embeddings, get_vector_client
    from copilot.knowledge import HelpSearch

    collection = os.environ.get("PINECONE_INDEX", "quickbasket_help").strip()
    min_score = float(os.environ.get("MIN_SCORE", "0.6"))
    return HelpSearch(
        get_vector_client(),
        get_embeddings(),
        collection=collection,
        min_score=min_score,
    )


def _default_desk(database_url: str | None = None) -> Any:
    """The real ticket desk, saved in Neon Postgres or SQLite (T1)."""
    from copilot.tickets import TicketDesk

    if database_url:
        return TicketDesk(database_url=database_url)
    return TicketDesk(_default_db_path() or ":memory:")


def create_app(
    model: Any = None,
    store: Any = None,
    desk: Any = None,
    search: Any = None,
    customers: dict[str, dict[str, Any]] | None = None,
    log_path: str = "logs/copilot.jsonl",
    frontend_origin: str | None = None,
    max_messages: int | None = None,
    database_url: str | None = None,
) -> FastAPI:
    """Build the backend; anything left as None comes from the settings."""
    is_real_runtime = model is None and store is None and desk is None
    pg_url = (
        database_url.strip()
        if database_url
        else (os.environ.get("DATABASE_URL", "").strip() if is_real_runtime else "")
    ) or None

    if model is None:
        from copilot.config import get_model

        model = get_model()
    if store is None:
        store = Store(
            db_path=None if pg_url else _default_db_path(),
            database_url=pg_url,
        )
    if customers is None:
        if pg_url:
            from copilot.db import load_customers_pg

            customers = load_customers_pg(pg_url) or load_customers()
        else:
            customers = load_customers()
    if search is None:
        search = _default_search()
    if desk is None:
        desk = _default_desk(database_url=pg_url)

    origin = (
        frontend_origin
        if frontend_origin is not None
        else os.environ.get("FRONTEND_ORIGIN", "").strip()
    )
    limit = (
        max_messages
        if max_messages is not None
        else int(os.environ.get("MAX_MESSAGES_PER_10_MIN", "20"))
    )

    checkpointer: Any = None
    if pg_url:
        from copilot.db import create_pg_checkpointer

        checkpointer = create_pg_checkpointer(pg_url)

    agent = build_customer_agent(
        model=model,
        store=store,
        desk=desk,
        search=search,
        customers=customers,
        checkpointer=checkpointer,
        log_path=log_path,
    )

    session_store: Any = PgSessionStore(pg_url) if pg_url else MemorySessionStore()
    rate_store: Any = (
        PgRateLimitStore(pg_url, max_messages=limit)
        if pg_url
        else MemoryRateLimitStore(max_messages=limit, now_fn=lambda: time.monotonic())
    )
    chat_history: Any = (
        PgChatHistoryStore(pg_url) if pg_url else MemoryChatHistoryStore()
    )

    def customer_of(authorization: str | None = Header(default=None)) -> str:
        """The logged-in customer for this token, or 401 (A2, A10)."""
        token = _token_from(authorization)
        customer_id = session_store.get_customer(token) if token is not None else None
        if customer_id is None:
            raise HTTPException(status_code=401, detail=NOT_LOGGED_IN)
        return customer_id

    def login_log(customer_id: str, ok: bool) -> None:
        """Log one login: normalized ID or "unknown", never last4 (A12)."""
        logged = customer_id if _VALID_ID.match(customer_id) else "unknown"
        log_event(
            log_path,
            "login",
            level="INFO" if ok else "WARNING",
            customer_id=logged,
            ok=ok,
        )

    def login_lock(customer_id: str) -> None:
        """Refuse a locked ID with 429 after 5 wrong tries in 10 minutes (G16)."""
        if rate_store.is_login_locked(customer_id):
            raise HTTPException(
                status_code=429,
                detail="Too many wrong tries. Please wait 10 minutes and try again.",
            )

    def rate_limit(customer_id: str) -> None:
        """Refuse with 429 over the message limit in 10 minutes (G15, A12-d)."""
        if not rate_store.allow_message(customer_id):
            log_event(
                log_path,
                "rate_limited",
                level="WARNING",
                customer_id=customer_id,
            )
            raise HTTPException(
                status_code=429,
                detail="Too many messages. Please wait a few minutes and try again.",
            )

    app = FastAPI(title="QuickBasket customer assistant")
    if origin:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=[origin],
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )

    @app.get("/api/health")
    def health() -> dict[str, str]:
        """A health check; no token and no customer needed (A8)."""
        return {"status": "ok"}

    @app.post("/api/login")
    def login(body: LoginBody) -> dict[str, Any]:
        """Check the ID and the last 4 digits, then start a session (A1)."""
        customer_id = _normalize_id(body.customer_id)
        login_lock(customer_id)
        if not check_login(customers, customer_id, body.last4):
            rate_store.record_failed_login(customer_id)
            login_log(customer_id, ok=False)
            raise HTTPException(status_code=401, detail=WRONG_LOGIN)
        token = _new_token()
        session_store.create(token, customer_id)
        rate_store.clear_failed_logins(customer_id)
        login_log(customer_id, ok=True)
        return {
            "token": token,
            "customer_id": customer_id,
            "name": customers[customer_id]["name"],
        }

    @app.post("/api/logout")
    def logout(
        customer_id: str = Depends(customer_of),
        authorization: str | None = Header(default=None),
    ) -> dict[str, bool]:
        """End the session; the token stops working (A2)."""
        token = _token_from(authorization)
        if token is not None:
            session_store.delete(token)
        return {"ok": True}

    @app.post("/api/chat")
    def chat(body: ChatBody, customer_id: str = Depends(customer_of)) -> dict[str, Any]:
        """One customer message through the assistant (A8, A9, T4, T9)."""
        rate_limit(customer_id)
        try:
            chat_history.assert_owner(customer_id, body.chat_id)
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        reason = detect_handover(body.message)
        result = chat_once(agent, customer_id, body.chat_id, body.message)
        if reason is not None and result["ticket"] is None:
            handover = handover_ticket(
                desk,
                model,
                customer_id,
                reason,
                body.message,
                summary=body.message,
                customers=customers,
            )
            if handover.get("ok"):
                result["ticket"] = {
                    "ticket_id": handover["ticket_id"],
                    "status": handover.get("status", "open"),
                }
        ticket = result["ticket"]
        if ticket is not None and "Our team replies within 24 hours." not in result["reply"]:
            result["reply"] = (
                f"{result['reply'].rstrip()} Ticket {ticket['ticket_id']} is "
                f"{ticket['status']}. Our team replies within 24 hours."
            ).strip()
        try:
            chat_history.record_turn(
                customer_id=customer_id,
                chat_id=body.chat_id,
                user_message=body.message,
                reply=result["reply"],
                sources=result["sources"],
                ticket=result["ticket"],
            )
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        return {"chat_id": body.chat_id, **result}

    @app.get("/api/chats")
    def my_chats(customer_id: str = Depends(customer_of)) -> dict[str, Any]:
        """List only this customer's recent chat threads."""
        return {"chats": chat_history.list_chats(customer_id)}

    @app.get("/api/chats/{chat_id}/messages")
    def chat_messages(
        chat_id: str, customer_id: str = Depends(customer_of)
    ) -> dict[str, Any]:
        """Return saved messages for one thread belonging to this customer."""
        messages = chat_history.get_messages(customer_id, chat_id)
        if messages is None:
            raise HTTPException(status_code=404, detail="Chat not found.")
        return {"chat_id": chat_id, "messages": messages}

    @app.get("/api/tickets")
    def my_tickets(customer_id: str = Depends(customer_of)) -> dict[str, Any]:
        """Only this customer's own tickets (A8, A4-i)."""
        return {"tickets": desk.for_customer(customer_id)}

    # Only serve static files if a legacy plain index.html exists off Vercel.
    if (WEB_DIR / "index.html").is_file() and not os.environ.get("VERCEL"):
        app.mount("/", StaticFiles(directory=str(WEB_DIR), html=True), name="web")

    return app
