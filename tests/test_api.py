"""Feature 5 backend tests (A1, A2, A8, A10 and the API log lines A12-b/d/e/f/g).

One test per acceptance criterion. Every test uses FastAPI's TestClient with a
fake model, a fake help search and a fake desk, so it needs no .env, no Gemini
and no network.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage

from copilot import cli
from copilot.api import create_app
from copilot.customer_agent import load_customers
from copilot.store import Store
from copilot.tickets import TicketDesk
from copilot.triage import TicketTriage
from tests.fakes import (
    HELP_CHUNKS,
    FakeChatModel,
    FakeDesk,
    FakeHelpSearch,
)

ROOT = Path(__file__).resolve().parents[1]
TODAY = "2026-12-21"
CUSTOMERS = load_customers(str(ROOT / "data" / "customers.json"))


def tool_call(name: str, **args: Any) -> AIMessage:
    """One scripted tool call."""
    return AIMessage(
        content="",
        tool_calls=[{"name": name, "args": args, "id": f"call_{name}", "type": "tool_call"}],
    )


def make_app(
    tmp_path: Path,
    replies: list[Any] | None = None,
    search: FakeHelpSearch | None = None,
    desk: Any = None,
    origin: str = "http://localhost:3000",
    max_messages: int | None = None,
    structured: list[Any] | None = None,
) -> tuple[TestClient, FakeChatModel]:
    """The backend with offline fakes and a temporary log."""
    model = FakeChatModel(
        replies=list(replies or []), structured_outputs=list(structured or [])
    )
    app = create_app(
        model=model,
        store=Store(data_dir=str(ROOT / "data"), today=TODAY),
        desk=desk if desk is not None else FakeDesk(),
        search=search if search is not None else FakeHelpSearch(results=[HELP_CHUNKS["delivery"]]),
        customers=CUSTOMERS,
        log_path=str(tmp_path / "copilot.jsonl"),
        frontend_origin=origin,
        max_messages=max_messages,
    )
    return TestClient(app), model


def login(client: TestClient, customer_id: str = "C-101", last4: str = "4567") -> Any:
    """Call the login endpoint."""
    return client.post("/api/login", json={"customer_id": customer_id, "last4": last4})


def auth(token: str) -> dict[str, str]:
    """The bearer header."""
    return {"Authorization": f"Bearer {token}"}


def log_lines(tmp_path: Path) -> list[dict[str, Any]]:
    """The JSON log lines written by this test."""
    path = tmp_path / "copilot.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


# A1: who can log in


def test_A1a_valid_login_starts_a_session(tmp_path: Path) -> None:
    client, _ = make_app(
        tmp_path,
        [
            tool_call("search_help", query="What is the delivery fee?"),
            "The delivery fee is Rs 150 per order. From: Delivery times and fees",
        ],
    )
    response = login(client)
    assert response.status_code == 200
    body = response.json()
    assert body["customer_id"] == "C-101"
    assert body["name"] == "Ayesha Siddiqui"
    assert body["token"]
    chat = client.post(
        "/api/chat",
        headers=auth(body["token"]),
        json={"chat_id": "chat-1", "message": "What is the delivery fee?"},
    )
    assert chat.status_code == 200
    assert "Delivery times and fees › Delivery fee" in chat.json()["sources"]


def test_A1b_wrong_digits_are_refused(tmp_path: Path) -> None:
    client, _ = make_app(tmp_path)
    response = login(client, "C-101", "0000")
    assert response.status_code == 401
    assert response.json() == {"detail": "Wrong customer ID or digits."}


def test_A1c_unknown_id_gets_the_same_message(tmp_path: Path) -> None:
    client, _ = make_app(tmp_path)
    response = login(client, "C-999", "4567")
    assert response.status_code == 401
    assert response.json() == {"detail": "Wrong customer ID or digits."}


def test_A1d_digits_belong_to_the_customer(tmp_path: Path) -> None:
    client, _ = make_app(tmp_path)
    assert login(client, "C-102", "5678").status_code == 200
    assert login(client, "C-101", "5678").status_code == 401


def test_A1e_login_matches_the_help_page(tmp_path: Path) -> None:
    client, _ = make_app(tmp_path)
    for customer in CUSTOMERS.values():
        digits = customer["phone"].replace("-", "")[-4:]
        response = login(client, customer["customer_id"], digits)
        assert response.status_code == 200, customer["customer_id"]


def test_A1f_id_is_normalized_everywhere(tmp_path: Path) -> None:
    client, _ = make_app(tmp_path, ["Hello."])
    response = login(client, " c-101 ", " 4567 ")
    assert response.status_code == 200
    assert response.json()["customer_id"] == "C-101"
    token = response.json()["token"]
    client.post(
        "/api/chat",
        headers=auth(token),
        json={"chat_id": "chat-1", "message": "Hello."},
    )
    lines = log_lines(tmp_path)
    assert all(line.get("customer_id") == "C-101" for line in lines)
    chat_lines = [line for line in lines if line.get("thread_id")]
    assert chat_lines
    assert all(line["thread_id"] == "C-101:chat-1" for line in chat_lines)
    assert "c-101" not in (tmp_path / "copilot.jsonl").read_text(encoding="utf-8")


# A2: the session token


def test_A2a_tokens_are_random_and_different(tmp_path: Path) -> None:
    client, _ = make_app(tmp_path)
    first = login(client).json()["token"]
    second = login(client).json()["token"]
    assert first != second
    for token in (first, second):
        assert len(token) >= 32
        assert not token.startswith("C-101")
        assert not token.startswith("4567")


def test_A2b_token_reaches_the_chat(tmp_path: Path) -> None:
    client, _ = make_app(
        tmp_path,
        [
            tool_call("search_help", query="What are your support hours?"),
            "Our team works from 9:00 AM to 11:00 PM, every day.",
        ],
        search=FakeHelpSearch(results=[HELP_CHUNKS["support"]]),
    )
    token = login(client).json()["token"]
    response = client.post(
        "/api/chat",
        headers=auth(token),
        json={"chat_id": "chat-1", "message": "What are your support hours?"},
    )
    assert response.status_code == 200
    assert response.json()["sources"] == ["Support hours and talking to a person › Support hours"]


def test_A2c_logout_kills_the_token(tmp_path: Path) -> None:
    client, _ = make_app(tmp_path)
    token = login(client).json()["token"]
    assert client.post("/api/logout", headers=auth(token)).json() == {"ok": True}
    response = client.post(
        "/api/chat",
        headers=auth(token),
        json={"chat_id": "chat-1", "message": "Hello"},
    )
    assert response.status_code == 401


# A8: the backend


def test_A8a_all_endpoints_exist(tmp_path: Path) -> None:
    client, _ = make_app(tmp_path)
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json() == {"status": "ok"}
    paths = client.app.openapi()["paths"]
    assert "post" in paths["/api/login"]
    assert "post" in paths["/api/logout"]
    assert "post" in paths["/api/chat"]
    assert "get" in paths["/api/tickets"]


def test_A8b_chat_and_my_tickets_answer(tmp_path: Path) -> None:
    desk = FakeDesk()
    desk.create("C-101", "asked_for_human", "Wants a person")
    desk.create("C-102", "refund_review", "Refund question")
    client, _ = make_app(
        tmp_path,
        [
            tool_call("search_help", query="What are your delivery hours?"),
            "We deliver from 9:00 AM to 9:00 PM.",
        ],
        desk=desk,
        search=FakeHelpSearch(results=[HELP_CHUNKS["hours"]]),
    )
    token = login(client).json()["token"]
    chat = client.post(
        "/api/chat",
        headers=auth(token),
        json={"chat_id": "chat-1", "message": "What are your delivery hours?"},
    )
    assert chat.status_code == 200
    body = chat.json()
    assert body["chat_id"] == "chat-1"
    assert body["reply"]
    assert body["sources"] == ["Delivery times and fees › Delivery hours"]
    assert body["ticket"] is None
    tickets = client.get("/api/tickets", headers=auth(token)).json()["tickets"]
    assert [ticket["ticket_id"] for ticket in tickets] == ["T-0001"]


# A10: who may call


def test_A10a_no_token_is_401(tmp_path: Path) -> None:
    client, fake = make_app(tmp_path)
    response = client.post(
        "/api/chat",
        json={"chat_id": "chat-1", "message": "What are your delivery hours?"},
    )
    assert response.status_code == 401
    assert "9:00" not in response.text
    assert fake.calls == []


def test_A10b_bad_token_is_401(tmp_path: Path) -> None:
    client, _ = make_app(tmp_path)
    headers = {"Authorization": "Bearer not-a-real-token"}
    assert (
        client.post(
            "/api/chat",
            headers=headers,
            json={"chat_id": "chat-1", "message": "Hello"},
        ).status_code
        == 401
    )
    assert client.get("/api/tickets", headers=headers).status_code == 401


def test_A10c_logged_out_token_is_401(tmp_path: Path) -> None:
    client, _ = make_app(tmp_path)
    token = login(client).json()["token"]
    client.post("/api/logout", headers=auth(token))
    response = client.post(
        "/api/chat",
        headers=auth(token),
        json={"chat_id": "chat-1", "message": "Hello"},
    )
    assert response.status_code == 401


def test_A10d_only_the_frontend_origin_is_allowed(tmp_path: Path) -> None:
    client, _ = make_app(tmp_path, origin="http://localhost:3000")
    allowed = client.get("/api/health", headers={"Origin": "http://localhost:3000"})
    assert allowed.headers.get("access-control-allow-origin") == "http://localhost:3000"
    refused = client.get("/api/health", headers={"Origin": "http://evil.example"})
    assert "access-control-allow-origin" not in refused.headers


# A12: the API log lines


def test_A12b_login_levels_and_ok(tmp_path: Path) -> None:
    client, _ = make_app(tmp_path)
    login(client, "C-101", "0000")
    token = login(client).json()["token"]
    lines = log_lines(tmp_path)
    wrong = [line for line in lines if line["event"] == "login" and line["ok"] is False]
    right = [line for line in lines if line["event"] == "login" and line["ok"] is True]
    assert wrong
    assert wrong[0]["level"] == "WARNING"
    assert wrong[0]["customer_id"] == "C-101"
    assert right
    assert right[0]["level"] == "INFO"
    assert right[0]["customer_id"] == "C-101"
    assert all(token not in json.dumps(line) for line in lines)


def test_A12d_new_events_and_levels(tmp_path: Path) -> None:
    client, _ = make_app(
        tmp_path,
        [
            tool_call("create_ticket", summary="Customer wants a person", reason="asked_for_human"),
            "I made a ticket.",
            tool_call("create_ticket", summary="Customer asked again", reason="asked_for_human"),
            "It is the same ticket.",
            tool_call("request_refund", order_id="QB-1001", sku="F-102", reason="expired"),
            "Your refund is paid.",
            tool_call("request_refund", order_id="QB-1009", sku="G-204", reason="damaged"),
            "Our team will check it.",
        ],
        max_messages=3,
    )
    token = login(client).json()["token"]
    for message in [
        "I want to talk to a person.",
        "I still want a person.",
        "Refund my milk.",
    ]:
        assert (
            client.post(
                "/api/chat",
                headers=auth(token),
                json={"chat_id": "chat-1", "message": message},
            ).status_code
            == 200
        )
    assert (
        client.post(
            "/api/chat",
            headers=auth(token),
            json={"chat_id": "chat-1", "message": "One more question."},
        ).status_code
        == 429
    )
    other = login(client, "C-109", "3455").json()["token"]
    assert (
        client.post(
            "/api/chat",
            headers=auth(other),
            json={"chat_id": "chat-2", "message": "Refund my rice."},
        ).status_code
        == 200
    )
    lines = log_lines(tmp_path)
    by_event = {line["event"]: line for line in lines}
    assert by_event["escalated"]["level"] == "INFO"
    assert by_event["escalated"]["reason"] == "asked_for_human"
    assert by_event["escalated"]["ticket_id"] == "T-0001"
    assert by_event["ticket_created"]["level"] == "INFO"
    assert by_event["ticket_created"]["ticket_id"] == "T-0001"
    assert by_event["ticket_created"]["reason"] == "asked_for_human"
    assert by_event["ticket_created"]["priority"] == "normal"
    assert by_event["ticket_updated"]["level"] == "INFO"
    assert by_event["ticket_updated"]["ticket_id"] == "T-0001"
    assert by_event["refund_paid"]["level"] == "INFO"
    assert by_event["refund_paid"]["refund_id"] == "RF-0001"
    assert by_event["refund_paid"]["amount"] == 520
    assert by_event["refund_ticket"]["level"] == "INFO"
    assert by_event["refund_ticket"]["ticket_id"] == "T-0002"
    assert by_event["refund_ticket"]["amount"] == 1650
    assert by_event["rate_limited"]["level"] == "WARNING"
    assert by_event["rate_limited"]["customer_id"] == "C-101"


def test_A12e_no_token_or_key_is_logged(tmp_path: Path, monkeypatch: Any) -> None:
    monkeypatch.setenv("GOOGLE_API_KEY", "test-google-key")
    monkeypatch.setenv("QDRANT_API_KEY", "test-vector-key")
    client, _ = make_app(
        tmp_path,
        [
            tool_call("search_help", query="What is the delivery fee?"),
            "Rs 150.",
        ],
        search=FakeHelpSearch(results=[HELP_CHUNKS["delivery"]]),
    )
    token = login(client).json()["token"]
    client.post(
        "/api/chat",
        headers=auth(token),
        json={"chat_id": "chat-1", "message": "What is the delivery fee?"},
    )
    text = (tmp_path / "copilot.jsonl").read_text(encoding="utf-8")
    assert token not in text
    assert "test-google-key" not in text
    assert "test-vector-key" not in text


def test_A12f_failed_login_uses_the_normalized_id(tmp_path: Path) -> None:
    client, _ = make_app(tmp_path)
    login(client, " c-999 ", "0000")
    lines = [line for line in log_lines(tmp_path) if line["event"] == "login"]
    assert lines[0]["customer_id"] == "C-999"
    assert "0000" not in json.dumps(lines[0])


def test_A12g_bad_id_logs_unknown(tmp_path: Path) -> None:
    client, _ = make_app(tmp_path)
    login(client, "shop-1", "4567")
    lines = [line for line in log_lines(tmp_path) if line["event"] == "login"]
    assert lines[0]["customer_id"] == "unknown"
    assert "4567" not in json.dumps(lines[0])


# Feature 6: T9, T12-e and T13


def test_T9a_reply_ends_with_ticket_status_and_24_hours(tmp_path: Path) -> None:
    desk = TicketDesk()
    client, _ = make_app(
        tmp_path,
        replies=["I asked our team to help."],
        desk=desk,
        structured=[
            TicketTriage(
                category="other",
                priority="normal",
                language="english",
                summary="Customer wants a person",
                needs_human=True,
            )
        ],
    )
    token = login(client).json()["token"]
    response = client.post(
        "/api/chat",
        headers=auth(token),
        json={"chat_id": "chat-1", "message": "I want to talk to a person"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["ticket"] == {"ticket_id": "T-0001", "status": "open"}
    assert body["reply"].endswith(
        "Ticket T-0001 is open. Our team replies within 24 hours."
    )
    assert desk.get("T-0001")["reason"] == "asked_for_human"


def test_T12e_no_token_or_personal_data(tmp_path: Path, monkeypatch: Any) -> None:
    db = str(tmp_path / "busy.db")
    desk = TicketDesk(db)
    monkeypatch.setenv("DB_PATH", db)
    monkeypatch.setenv("STORE_TODAY", TODAY)
    monkeypatch.setenv("GOOGLE_API_KEY", "test-google-key")
    monkeypatch.setattr(cli, "LOG_PATH", str(tmp_path / "copilot.jsonl"))
    client, _ = make_app(
        tmp_path,
        replies=[
            tool_call(
                "create_ticket",
                summary="Customer wants a person",
                reason="asked_for_human",
            ),
            "I made a ticket.",
            tool_call(
                "request_refund", order_id="QB-1001", sku="F-102", reason="expired"
            ),
            "Your refund is paid.",
        ],
        desk=desk,
    )
    token = login(client).json()["token"]
    for message in [
        "I want to talk to a person",
        "Refund my milk, call 0300-1234567 or email me@example.com",
    ]:
        response = client.post(
            "/api/chat",
            headers=auth(token),
            json={"chat_id": "chat-1", "message": message},
        )
        assert response.status_code == 200
    cli.main(["staff", "status", "T-0001", "in_progress"])
    lines = log_lines(tmp_path)
    events = {line["event"] for line in lines}
    assert {
        "login",
        "message_in",
        "message_out",
        "ticket_created",
        "escalated",
        "refund_paid",
        "ticket_updated",
    } <= events
    assert all(line.get("customer_id") for line in lines)
    text = json.dumps(lines)
    assert token not in text
    for leaked in ("0300-1234567", "me@example.com", "test-google-key"):
        assert leaked not in text


def test_T13b_no_customer_endpoint_for_changes(tmp_path: Path) -> None:
    client, _ = make_app(tmp_path)
    paths = client.app.openapi()["paths"]
    assert set(paths) == {
        "/api/health",
        "/api/login",
        "/api/logout",
        "/api/chat",
        "/api/chats",
        "/api/chats/{chat_id}/messages",
        "/api/tickets",
    }
    assert list(paths["/api/tickets"]) == ["get"]
    assert not any("approve" in path or "status" in path for path in paths)
