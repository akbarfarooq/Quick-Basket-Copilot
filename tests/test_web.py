"""Feature 7 / 9 customer Next.js web chat tests (W1 to W8).

One test per acceptance criterion (28 tests total). Every test uses FastAPI's
TestClient with offline fakes from tests/fakes.py and inspects the Next.js
source files in web/src/ plus backend API responses. No test needs .env,
Gemini, Pinecone, Neon Postgres, or the network.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage

from copilot.api import create_app
from copilot.customer_agent import load_customers
from copilot.store import Store
from copilot.tickets import TicketDesk
from copilot.triage import TicketTriage
from tests.fakes import HELP_CHUNKS, FakeChatModel, FakeDesk, FakeHelpSearch

ROOT = Path(__file__).resolve().parents[1]
WEB_SRC = ROOT / "web" / "src"
TODAY = "2026-12-21"
CUSTOMERS = load_customers(str(ROOT / "data" / "customers.json"))

REFUND_PAID_CHUNK = {
    "text": "Approved refunds reach you in 3 to 5 working days. The delivery fee is not refunded.",
    "source": "Refund policy › How refunds are paid",
    "file": "07-refund-policy.md",
    "score": 0.92,
}

CHANGED_MIND_CHUNK = {
    "text": "Within 7 days of delivery. Changed mind is allowed for these items.",
    "source": "Refund time limits › Grocery and household items",
    "file": "08-refund-time-limits.md",
    "score": 0.91,
}

URGENT_SOURCE = "Support hours and talking to a person › Urgent problems"


def tool_call(name: str, **args: Any) -> AIMessage:
    """One scripted tool call."""
    return AIMessage(
        content="",
        tool_calls=[
            {"name": name, "args": args, "id": f"call_{name}", "type": "tool_call"}
        ],
    )


def make_app(
    tmp_path: Path,
    replies: list[Any] | None = None,
    search: FakeHelpSearch | None = None,
    desk: Any = None,
    structured: list[Any] | None = None,
) -> tuple[TestClient, FakeChatModel]:
    """The backend with offline fakes and a temporary log."""
    model = FakeChatModel(
        replies=list(replies or []),
        structured_outputs=list(structured or []),
    )
    app = create_app(
        model=model,
        store=Store(data_dir=str(ROOT / "data"), today=TODAY),
        desk=desk if desk is not None else FakeDesk(),
        search=(
            search
            if search is not None
            else FakeHelpSearch(results=[HELP_CHUNKS["delivery"]])
        ),
        customers=CUSTOMERS,
        log_path=str(tmp_path / "copilot.jsonl"),
    )
    return TestClient(app), model


def login(client: TestClient, customer_id: str = "C-101", last4: str = "4567") -> Any:
    """Call /api/login."""
    return client.post("/api/login", json={"customer_id": customer_id, "last4": last4})


def auth(token: str) -> dict[str, str]:
    """Bearer header."""
    return {"Authorization": f"Bearer {token}"}


def read_src(rel: str) -> str:
    """Read a Next.js source file from web/src/."""
    return (WEB_SRC / rel).read_text(encoding="utf-8")


# W1: the login screen


def test_W1a_login_opens_chat(tmp_path: Path) -> None:
    client, _ = make_app(tmp_path)
    login_tsx = read_src("components/LoginForm.tsx")
    assert 'id="login-view"' in login_tsx
    assert 'id="customer-id"' in login_tsx
    assert 'id="last4"' in login_tsx
    assert 'id="login-btn"' in login_tsx
    assert 'router.replace("/chat")' in login_tsx
    assert 'id="chat-view"' in read_src("components/ChatWindow.tsx")
    res = login(client, "C-101", "4567")
    assert res.status_code == 200
    assert res.json()["customer_id"] == "C-101"
    assert res.json()["name"] == "Ayesha Siddiqui"


def test_W1b_same_message_for_wrong_id_and_digits(tmp_path: Path) -> None:
    client, _ = make_app(tmp_path)
    bad_digits = login(client, "C-101", "0000")
    bad_id = login(client, "C-999", "0000")
    assert bad_digits.status_code == 401
    assert bad_id.status_code == 401
    assert bad_digits.json() == {"detail": "Wrong customer ID or digits."}
    assert bad_id.json() == bad_digits.json()
    login_tsx = read_src("components/LoginForm.tsx")
    assert "Wrong customer ID or digits." in login_tsx
    assert 'id="login-message"' in login_tsx


def test_W1c_lock_message_after_five_tries(tmp_path: Path) -> None:
    client, _ = make_app(tmp_path)
    for _ in range(5):
        assert login(client, "C-101", "0000").status_code == 401
    locked = login(client, "C-101", "4567")
    assert locked.status_code == 429
    detail = locked.json()["detail"]
    assert "10 minutes" in detail
    assert "4567" not in detail
    assert "0000" not in detail
    login_tsx = read_src("components/LoginForm.tsx")
    assert "429" in login_tsx
    assert "setLocked(true)" in login_tsx
    assert 'setLast4("")' in login_tsx
    assert "disabled={busy || locked}" in login_tsx


def test_W1d_login_trims_and_ignores_case(tmp_path: Path) -> None:
    client, _ = make_app(tmp_path)
    res = login(client, " c-101 ", " 4567 ")
    assert res.status_code == 200
    assert res.json()["customer_id"] == "C-101"
    login_tsx = read_src("components/LoginForm.tsx")
    assert ".trim().toUpperCase()" in login_tsx
    assert ".trim()" in login_tsx


# W2: the chat screen and the working state


def test_W2a_send_disabled_and_typing_while_working(tmp_path: Path) -> None:
    _client, _ = make_app(tmp_path)
    chat_tsx = read_src("components/ChatWindow.tsx")
    assert 'id="conversation"' in chat_tsx
    assert 'id="message-input"' in chat_tsx
    assert 'id="send-btn"' in chat_tsx
    assert 'id="typing-note"' in chat_tsx
    assert "typing…" in chat_tsx
    assert "disabled={busy || !draft.trim()}" in chat_tsx


def test_W2b_answer_clears_typing_and_enables_send(tmp_path: Path) -> None:
    client, _ = make_app(
        tmp_path,
        [
            tool_call("search_help", query="What is the delivery fee?"),
            "The delivery fee is Rs 150 per order.",
        ],
        search=FakeHelpSearch(results=[HELP_CHUNKS["delivery"]]),
    )
    token = login(client).json()["token"]
    res = client.post(
        "/api/chat",
        headers=auth(token),
        json={"chat_id": "chat-1", "message": "What is the delivery fee?"},
    )
    assert res.status_code == 200
    assert "Rs 150" in res.json()["reply"]
    chat_tsx = read_src("components/ChatWindow.tsx")
    assert "setBusy(true)" in chat_tsx
    assert "setBusy(false)" in chat_tsx
    assert "finally" in chat_tsx


def test_W2c_no_double_send(tmp_path: Path) -> None:
    _client, _ = make_app(tmp_path)
    chat_tsx = read_src("components/ChatWindow.tsx")
    send_fn = chat_tsx.split("async function sendMessage(", 1)[1].split(
        "async function ", 1
    )[0]
    assert "if (busy" in send_fn
    assert send_fn.index("setBusy(true)") < send_fn.index("chatRequest(")


# W3: sources under an answer


def test_W3a_source_under_refund_answer(tmp_path: Path) -> None:
    client, _ = make_app(
        tmp_path,
        [
            tool_call("search_help", query="How are refunds paid?"),
            "Approved refunds reach you in 3 to 5 working days.",
        ],
        search=FakeHelpSearch(results=[REFUND_PAID_CHUNK]),
    )
    token = login(client).json()["token"]
    res = client.post(
        "/api/chat",
        headers=auth(token),
        json={"chat_id": "chat-1", "message": "How are refunds paid?"},
    )
    assert res.status_code == 200
    assert res.json()["sources"] == ["Refund policy › How refunds are paid"]
    assert "SourcePills" in read_src("components/ChatWindow.tsx")


def test_W3b_two_sources_once_in_order(tmp_path: Path) -> None:
    client, _ = make_app(
        tmp_path,
        [
            tool_call("search_help", query="When do you deliver and what does it cost?"),
            "We deliver from 9:00 AM to 9:00 PM. The delivery fee is Rs 150 per order.",
        ],
        search=FakeHelpSearch(
            results=[HELP_CHUNKS["hours"], HELP_CHUNKS["delivery"], HELP_CHUNKS["hours"]]
        ),
    )
    token = login(client).json()["token"]
    res = client.post(
        "/api/chat",
        headers=auth(token),
        json={
            "chat_id": "chat-1",
            "message": "When do you deliver and what does it cost?",
        },
    )
    assert res.status_code == 200
    assert res.json()["sources"] == [
        "Delivery times and fees › Delivery hours",
        "Delivery times and fees › Delivery fee",
    ]
    sources_tsx = read_src("components/SourcePills.tsx")
    assert "new Set" in sources_tsx
    assert "seen" in sources_tsx


def test_W3c_no_source_line_without_help_search(tmp_path: Path) -> None:
    client, _ = make_app(
        tmp_path,
        [
            tool_call("get_order", order_id="QB-1001"),
            "Your order QB-1001 was delivered.",
        ],
    )
    token = login(client).json()["token"]
    res = client.post(
        "/api/chat",
        headers=auth(token),
        json={"chat_id": "chat-1", "message": "Where is my order QB-1001?"},
    )
    assert res.status_code == 200
    assert res.json()["sources"] == []
    assert "return null" in read_src("components/SourcePills.tsx")


# W4: the ticket in the chat


def test_W4a_ticket_number_status_and_24_hours(tmp_path: Path) -> None:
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
    res = client.post(
        "/api/chat",
        headers=auth(token),
        json={"chat_id": "chat-1", "message": "I want to talk to a person"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["ticket"] == {"ticket_id": "T-0001", "status": "open"}
    assert "Our team replies within 24 hours." in body["reply"]
    chip_tsx = read_src("components/TicketChip.tsx")
    assert "Our team replies within 24 hours." in chip_tsx


def test_W4b_existing_ticket_shows_current_status(tmp_path: Path) -> None:
    desk = FakeDesk()
    desk.create("C-101", "asked_for_human", "Wants a person")
    desk.set_status("T-0001", "waiting_on_customer")
    client, _ = make_app(
        tmp_path,
        replies=[
            tool_call("create_ticket", summary="Asking again", reason="asked_for_human"),
            "Your ticket is already open with our team.",
        ],
        desk=desk,
    )
    token = login(client).json()["token"]
    res = client.post(
        "/api/chat",
        headers=auth(token),
        json={"chat_id": "chat-1", "message": "Still need a person"},
    )
    assert res.status_code == 200
    assert res.json()["ticket"] == {
        "ticket_id": "T-0001",
        "status": "waiting_on_customer",
    }
    assert "Our team replies within 24 hours." in res.json()["reply"]
    chip_tsx = read_src("components/TicketChip.tsx")
    assert "ticket.ticket_id" in chip_tsx
    assert "ticket.status" in chip_tsx


def test_W4c_refund_ticket_shows_no_refund_number(tmp_path: Path) -> None:
    client, _ = make_app(
        tmp_path,
        replies=[
            tool_call(
                "request_refund", order_id="QB-1009", sku="G-204", reason="damaged"
            ),
            "Our team will check this refund request.",
        ],
    )
    token = login(client, "C-109", "3455").json()["token"]
    res = client.post(
        "/api/chat",
        headers=auth(token),
        json={"chat_id": "chat-1", "message": "Refund my rice"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["ticket"] == {"ticket_id": "T-0001", "status": "open"}
    assert "RF-" not in body["reply"]
    assert "Our team replies within 24 hours." in body["reply"]


# W5: my tickets


def test_W5a_only_my_tickets_with_staff_reply(tmp_path: Path) -> None:
    desk = FakeDesk()
    desk.create("C-101", "refund_review", "Refund for F-102 (Rs 520)")
    desk.reply(
        "T-0001", "Your refund is approved and reaches you in 3 to 5 working days."
    )
    desk.create("C-102", "asked_for_human", "Other customer ticket")
    client, _ = make_app(tmp_path, desk=desk)
    token = login(client, "C-101", "4567").json()["token"]
    tickets = client.get("/api/tickets", headers=auth(token)).json()["tickets"]
    assert len(tickets) == 1
    assert tickets[0]["ticket_id"] == "T-0001"
    assert tickets[0]["status"] == "waiting_on_customer"
    assert tickets[0]["summary"] == "Refund for F-102 (Rs 520)"
    assert (
        tickets[0]["staff_reply"]
        == "Your refund is approved and reaches you in 3 to 5 working days."
    )
    tickets_tsx = read_src("components/TicketsList.tsx")
    assert "fetchTickets" in tickets_tsx
    assert "staff_reply" in tickets_tsx


def test_W5b_internal_note_is_hidden(tmp_path: Path) -> None:
    desk = FakeDesk()
    desk.create("C-101", "refund_review", "Refund check")
    desk.add_note("T-0001", "Customer called twice; do not refund")
    client, _ = make_app(tmp_path, desk=desk)
    token = login(client).json()["token"]
    res = client.get("/api/tickets", headers=auth(token))
    assert res.status_code == 200
    assert "Customer called twice; do not refund" not in res.text
    assert "internal_note" not in res.text
    assert "internal_note" not in read_src("components/TicketsList.tsx")


def test_W5c_empty_ticket_list(tmp_path: Path) -> None:
    client, _ = make_app(tmp_path)
    token = login(client).json()["token"]
    res = client.get("/api/tickets", headers=auth(token))
    assert res.status_code == 200
    assert res.json() == {"tickets": []}
    tickets_tsx = read_src("components/TicketsList.tsx")
    assert "You have no tickets yet." in tickets_tsx
    assert "Talk to a person" in tickets_tsx


def test_W5d_all_my_tickets_any_status(tmp_path: Path) -> None:
    desk = FakeDesk()
    desk.create("C-101", "refund_review", "Old issue", order_id="QB-1001")
    desk.set_status("T-0001", "closed")
    desk.create("C-101", "asked_for_human", "New issue", order_id="QB-1002")
    client, _ = make_app(tmp_path, desk=desk)
    token = login(client).json()["token"]
    tickets = client.get("/api/tickets", headers=auth(token)).json()["tickets"]
    assert [(t["ticket_id"], t["status"]) for t in tickets] == [
        ("T-0001", "closed"),
        ("T-0002", "open"),
    ]


# W6: talk to a person


def test_W6a_talk_to_person_creates_asked_for_human(tmp_path: Path) -> None:
    desk = TicketDesk()
    client, _ = make_app(
        tmp_path,
        replies=["I handed your chat to our team."],
        desk=desk,
        structured=[
            TicketTriage(
                category="other",
                priority="normal",
                language="english",
                summary="Customer asked for a person",
                needs_human=True,
            )
        ],
    )
    token = login(client).json()["token"]
    res = client.post(
        "/api/chat",
        headers=auth(token),
        json={"chat_id": "chat-1", "message": "I want to talk to a person."},
    )
    assert res.status_code == 200
    assert res.json()["ticket"] == {"ticket_id": "T-0001", "status": "open"}
    assert desk.get("T-0001")["reason"] == "asked_for_human"
    chat_tsx = read_src("components/ChatWindow.tsx")
    assert 'id="talk-btn"' in chat_tsx
    assert "handleTalkToPerson" in chat_tsx


def test_W6b_talk_to_person_reuses_the_active_ticket(tmp_path: Path) -> None:
    desk = FakeDesk()
    desk.create("C-101", "asked_for_human", "First request", order_id="QB-1001")
    client, _ = make_app(
        tmp_path,
        replies=[
            tool_call(
                "create_ticket",
                summary="Asked again about QB-1001",
                reason="asked_for_human",
                order_id="QB-1001",
            ),
            "We already have your open ticket.",
        ],
        desk=desk,
    )
    token = login(client).json()["token"]
    res = client.post(
        "/api/chat",
        headers=auth(token),
        json={
            "chat_id": "chat-1",
            "message": "I want to talk to a person about QB-1001.",
        },
    )
    assert res.status_code == 200
    assert res.json()["ticket"] == {"ticket_id": "T-0001", "status": "open"}
    assert len(desk.tickets) == 1


def test_W6c_talk_to_person_button_is_disabled_while_running(tmp_path: Path) -> None:
    _client, _ = make_app(tmp_path)
    chat_tsx = read_src("components/ChatWindow.tsx")
    assert "disabled={busy}" in chat_tsx
    talk_fn = chat_tsx.split("async function handleTalkToPerson(", 1)[1].split(
        "function ", 1
    )[0]
    assert "if (busy)" in talk_fn


# W7: new chat and log out


def test_W7a_new_chat_forgets_the_old_one(tmp_path: Path) -> None:
    client, model = make_app(
        tmp_path,
        replies=[
            tool_call("search_help", query="What is the delivery fee?"),
            "The delivery fee is Rs 150 per order.",
            tool_call("search_help", query="Can I get a refund if I changed my mind?"),
            "Within 7 days of delivery. Changed mind is allowed for these items.",
        ],
        search=FakeHelpSearch(
            answers=[
                {"found": True, "results": [HELP_CHUNKS["delivery"]], "error": None},
                {"found": True, "results": [CHANGED_MIND_CHUNK], "error": None},
            ]
        ),
    )
    token = login(client).json()["token"]
    first = client.post(
        "/api/chat",
        headers=auth(token),
        json={"chat_id": "chat-1", "message": "What is the delivery fee?"},
    )
    assert first.status_code == 200
    second = client.post(
        "/api/chat",
        headers=auth(token),
        json={
            "chat_id": "chat-2",
            "message": "Can I get a refund if I changed my mind?",
        },
    )
    assert second.status_code == 200
    assert second.json()["sources"] == [
        "Refund time limits › Grocery and household items"
    ]
    last_call_text = " ".join(str(m.content) for m in model.calls[-1])
    assert "delivery fee" not in last_call_text.lower()
    assert "handleNewChat" in read_src("components/AppHeader.tsx")
    assert "epochRef" in read_src("components/ChatWindow.tsx")


def test_W7b_logout_forgets_the_session(tmp_path: Path) -> None:
    client, _ = make_app(tmp_path)
    token = login(client).json()["token"]
    res = client.post("/api/logout", headers=auth(token))
    assert res.status_code == 200
    assert res.json() == {"ok": True}
    after = client.post(
        "/api/chat",
        headers=auth(token),
        json={"chat_id": "chat-1", "message": "Hello"},
    )
    assert after.status_code == 401
    assert "sessionStorage.removeItem" in read_src("lib/session.ts")
    assert 'router.replace("/login")' in read_src("components/AuthProvider.tsx")


def test_W7c_back_after_logout_stays_logged_out(tmp_path: Path) -> None:
    _client, _ = make_app(tmp_path)
    provider = read_src("components/AuthProvider.tsx")
    layout = read_src("app/(app)/layout.tsx")
    assert "pageshow" in provider
    assert "!session" in layout
    assert 'router.replace("/login")' in layout


def test_W7d_new_login_starts_a_fresh_chat(tmp_path: Path) -> None:
    _client, _ = make_app(tmp_path)
    login_tsx = read_src("components/LoginForm.tsx")
    chat_index = read_src("app/(app)/chat/page.tsx")
    assert 'router.replace("/chat")' in login_tsx
    assert "makeChatId()" in chat_index


# W8: safe page, phone-sized


def test_W8a_no_secrets_and_only_the_backend(tmp_path: Path) -> None:
    _client, _ = make_app(tmp_path)
    secret_patterns = [
        re.compile(r"AIza[0-9A-Za-z_-]{20,}"),
        re.compile(r"pcsk_[0-9A-Za-z_-]{10,}"),
        re.compile(r"sk-[0-9A-Za-z_-]{20,}"),
        re.compile(r"GOOGLE_API_KEY|GEMINI_API_KEY|PINECONE_API_KEY|QDRANT_API_KEY"),
    ]
    for path in WEB_SRC.rglob("*"):
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        for pattern in secret_patterns:
            assert not pattern.search(text), f"Secret-like text in {path}"
        assert "generativelanguage.googleapis.com" not in text
        assert "pinecone.io" not in text
        assert "qdrant" not in text.lower()

    api_ts = read_src("lib/api.ts")
    fetches = re.findall(r'fetch\(["\'`]([^"\'`]+)["\'`]', api_ts)
    assert fetches
    assert all(url.startswith("/api/") for url in fetches)


def test_W8b_no_password_pin_cnic_or_card_field(tmp_path: Path) -> None:
    _client, _ = make_app(tmp_path)
    login_tsx = read_src("components/LoginForm.tsx").lower()
    inputs = re.findall(r"<input\b[\s\S]*?/>", login_tsx)
    assert len(inputs) == 2
    assert 'type="password"' not in login_tsx
    for tag in inputs:
        for forbidden in ("password", "pin", "cnic", "card"):
            assert forbidden not in tag, f"Forbidden field in {tag}"
    assert 'id="customer-id"' in login_tsx
    assert 'id="last4"' in login_tsx


def test_W8c_phone_screen_has_every_control(tmp_path: Path) -> None:
    _client, _ = make_app(tmp_path)
    layout = read_src("app/layout.tsx")
    assert "viewport" in layout
    combined = (
        read_src("components/LoginForm.tsx")
        + read_src("components/ChatWindow.tsx")
        + read_src("components/AppHeader.tsx")
    )
    for control_id in (
        "customer-id",
        "last4",
        "login-btn",
        "message-input",
        "send-btn",
        "talk-btn",
        "my-tickets-btn",
        "new-chat-btn",
        "logout-btn",
    ):
        assert f'id="{control_id}"' in combined
    css = read_src("app/globals.css")
    assert "overflow-x: hidden" in css
    assert "min-width: 0" in css


def test_W8d_long_source_wraps_on_a_phone(tmp_path: Path) -> None:
    client, _ = make_app(
        tmp_path,
        [
            tool_call("search_help", query="urgent problem"),
            "Call our urgent support line during support hours.",
        ],
        search=FakeHelpSearch(
            results=[
                {
                    "text": "For urgent problems call our support team.",
                    "source": URGENT_SOURCE,
                    "file": "16-support-hours-and-contact.md",
                    "score": 0.9,
                }
            ]
        ),
    )
    token = login(client).json()["token"]
    res = client.post(
        "/api/chat",
        headers=auth(token),
        json={"chat_id": "chat-1", "message": "urgent problem"},
    )
    assert res.status_code == 200
    assert res.json()["sources"] == [URGENT_SOURCE]
    css = read_src("app/globals.css")
    assert "overflow-wrap: anywhere" in css
    assert "wrap-anywhere" in read_src("components/SourcePills.tsx")
