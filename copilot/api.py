"""Feature 5: the QuickBasket customer backend (A1, A2, A8, A10, A12).

A small FastAPI app around the customer assistant: login with a customer ID and
the last 4 phone digits, a random session token, chat, my tickets, logout and
health. Sessions and the rate-limit counters live in the app's memory, so two
apps never share them.
"""

from __future__ import annotations

import os
import re
import secrets
import time
from collections import deque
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
from copilot.store import Store
from copilot.tickets import detect_handover

WRONG_LOGIN = "Wrong customer ID or digits."
NOT_LOGGED_IN = "Please log in first."
WEB_DIR = Path(__file__).resolve().parents[1] / "web"
_WINDOW_SECONDS = 600
_WRONG_TRIES = 5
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


def _default_search() -> Any:
    """The real help search from the settings (Feature 4)."""
    from copilot.config import get_embeddings, get_vector_client
    from copilot.knowledge import HelpSearch

    collection = os.environ.get("PINECONE_INDEX", "quickbasket_help").strip()
    return HelpSearch(get_vector_client(), get_embeddings(), collection=collection)


def _default_desk() -> Any:
    """The real ticket desk, saved in the database from the settings (T1)."""
    from copilot.tickets import TicketDesk

    return TicketDesk(os.environ.get("DB_PATH", ":memory:"))


def create_app(
    model: Any = None,
    store: Any = None,
    desk: Any = None,
    search: Any = None,
    customers: dict[str, dict[str, Any]] | None = None,
    log_path: str = "logs/copilot.jsonl",
    frontend_origin: str | None = None,
    max_messages: int | None = None,
) -> FastAPI:
    """Build the backend; anything left as None comes from the settings."""
    if model is None:
        from copilot.config import get_model

        model = get_model()
    if store is None:
        store = Store(db_path=os.environ.get("DB_PATH", "").strip() or None)
    if customers is None:
        customers = load_customers()
    if search is None:
        search = _default_search()
    if desk is None:
        desk = _default_desk()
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

    agent = build_customer_agent(
        model=model,
        store=store,
        desk=desk,
        search=search,
        customers=customers,
        log_path=log_path,
    )
    sessions: dict[str, str] = {}
    message_times: dict[str, deque[float]] = {}
    failed_logins: dict[str, deque[float]] = {}

    def customer_of(authorization: str | None = Header(default=None)) -> str:
        """The logged-in customer for this token, or 401 (A2, A10)."""
        token = _token_from(authorization)
        customer_id = sessions.get(token) if token is not None else None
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
        now = time.monotonic()
        tries = failed_logins.get(customer_id, deque())
        while tries and now - tries[0] > _WINDOW_SECONDS:
            tries.popleft()
        failed_logins[customer_id] = tries
        if len(tries) >= _WRONG_TRIES:
            raise HTTPException(
                status_code=429,
                detail="Too many wrong tries. Please wait 10 minutes and try again.",
            )

    def rate_limit(customer_id: str) -> None:
        """Refuse with 429 over the message limit in 10 minutes (G15, A12-d)."""
        now = time.monotonic()
        times = message_times.get(customer_id, deque())
        while times and now - times[0] > _WINDOW_SECONDS:
            times.popleft()
        if len(times) >= limit:
            message_times[customer_id] = times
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
        times.append(now)
        message_times[customer_id] = times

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
            failed_logins.setdefault(customer_id, deque()).append(time.monotonic())
            login_log(customer_id, ok=False)
            raise HTTPException(status_code=401, detail=WRONG_LOGIN)
        token = _new_token()
        sessions[token] = customer_id
        failed_logins.pop(customer_id, None)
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
            sessions.pop(token, None)
        return {"ok": True}

    @app.post("/api/chat")
    def chat(body: ChatBody, customer_id: str = Depends(customer_of)) -> dict[str, Any]:
        """One customer message through the assistant (A8, A9, T4, T9)."""
        rate_limit(customer_id)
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
        return {"chat_id": body.chat_id, **result}

    @app.get("/api/tickets")
    def my_tickets(customer_id: str = Depends(customer_of)) -> dict[str, Any]:
        """Only this customer's own tickets (A8, A4-i)."""
        return {"tickets": desk.for_customer(customer_id)}

    if WEB_DIR.is_dir():
        app.mount("/", StaticFiles(directory=str(WEB_DIR), html=True), name="web")

    return app
