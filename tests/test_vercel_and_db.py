"""Offline tests for Vercel adapter, Neon helpers, and persistent state stores."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from copilot.api import _default_db_path, create_app
from copilot.customer_agent import load_customers
from copilot.db import normalize_postgres_url
from copilot.logs import log_event
from copilot.pg_state import (
    MemoryChatHistoryStore,
    MemoryRateLimitStore,
    MemorySessionStore,
    hash_token,
)
from copilot.store import Store
from tests.fakes import HELP_CHUNKS, FakeChatModel, FakeDesk, FakeHelpSearch

ROOT = Path(__file__).resolve().parents[1]
CUSTOMERS = load_customers(str(ROOT / "data" / "customers.json"))
TODAY = "2026-12-21"


def _make_client(tmp_path: Path, replies: list[Any] | None = None) -> TestClient:
    model = FakeChatModel(replies=list(replies or ["Sure! The fee is Rs 150."]))
    app = create_app(
        model=model,
        store=Store(data_dir=str(ROOT / "data"), today=TODAY),
        desk=FakeDesk(),
        search=FakeHelpSearch(results=[HELP_CHUNKS["delivery"]]),
        customers=CUSTOMERS,
        log_path=str(tmp_path / "copilot.jsonl"),
    )
    return TestClient(app)


def test_vercel_skips_static_mount_for_nextjs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("VERCEL", "1")
    client = _make_client(tmp_path)
    assert client.get("/api/health").json() == {"status": "ok"}
    assert client.get("/package.json").status_code == 404
    assert client.get("/").status_code == 404


def test_default_db_path_uses_tmp_on_vercel(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setenv("DB_PATH", "db/quickbasket.db")
    assert _default_db_path() == "/tmp/quickbasket.db"

    monkeypatch.setenv("DB_PATH", "")
    assert _default_db_path() == "/tmp/quickbasket.db"

    monkeypatch.delenv("VERCEL", raising=False)
    monkeypatch.setenv("DB_PATH", "db/quickbasket.db")
    assert _default_db_path() == "db/quickbasket.db"


def test_normalize_postgres_url_adds_sslmode_for_neon() -> None:
    raw = "postgres://user:pass@ep-demo-pooler.us-east-1.aws.neon.tech/neondb"
    normalized = normalize_postgres_url(raw)
    assert normalized.startswith("postgresql://")
    assert "sslmode=require" in normalized


def test_session_store_hashes_tokens_only() -> None:
    store = MemorySessionStore()
    raw_token = "super-secret-session-token-123"
    store.create(raw_token, "C-101")
    assert raw_token not in store._sessions
    assert hash_token(raw_token) in store._sessions
    assert store.get_customer(raw_token) == "C-101"
    store.delete(raw_token)
    assert store.get_customer(raw_token) is None


def test_rate_limit_store_enforces_login_and_message_limits() -> None:
    limits = MemoryRateLimitStore(max_messages=2, max_wrong_logins=3)
    for _ in range(3):
        assert not limits.is_login_locked("C-101")
        limits.record_failed_login("C-101")
    assert limits.is_login_locked("C-101")
    limits.clear_failed_logins("C-101")
    assert not limits.is_login_locked("C-101")

    assert limits.allow_message("C-101") is True
    assert limits.allow_message("C-101") is True
    assert limits.allow_message("C-101") is False


def test_chat_history_isolates_customers() -> None:
    history = MemoryChatHistoryStore()
    history.record_turn(
        customer_id="C-101",
        chat_id="chat-abc",
        user_message="Delivery fee?",
        reply="Rs 150.",
        sources=["Delivery times and fees › Delivery fee"],
        ticket=None,
    )
    assert len(history.list_chats("C-101")) == 1
    assert history.list_chats("C-102") == []
    assert history.get_messages("C-102", "chat-abc") is None
    with pytest.raises(PermissionError):
        history.record_turn("C-102", "chat-abc", "Hi", "No", [], None)


def test_api_chats_and_messages_endpoints(tmp_path: Path) -> None:
    client = _make_client(tmp_path, ["Delivery is Rs 150."])
    t1 = client.post(
        "/api/login", json={"customer_id": "C-101", "last4": "4567"}
    ).json()["token"]
    t2 = client.post(
        "/api/login", json={"customer_id": "C-102", "last4": "5678"}
    ).json()["token"]

    res = client.post(
        "/api/chat",
        headers={"Authorization": f"Bearer {t1}"},
        json={"chat_id": "chat-1", "message": "What is the delivery fee?"},
    )
    assert res.status_code == 200

    chats = client.get(
        "/api/chats", headers={"Authorization": f"Bearer {t1}"}
    ).json()["chats"]
    assert len(chats) == 1
    assert chats[0]["chat_id"] == "chat-1"

    msgs = client.get(
        "/api/chats/chat-1/messages", headers={"Authorization": f"Bearer {t1}"}
    )
    assert msgs.status_code == 200
    assert [m["role"] for m in msgs.json()["messages"]] == ["customer", "assistant"]

    # Another customer cannot read or post to C-101's thread.
    assert (
        client.get(
            "/api/chats/chat-1/messages", headers={"Authorization": f"Bearer {t2}"}
        ).status_code
        == 404
    )
    assert (
        client.post(
            "/api/chat",
            headers={"Authorization": f"Bearer {t2}"},
            json={"chat_id": "chat-1", "message": "Sneaky"},
        ).status_code
        == 403
    )


def test_log_event_prints_masked_json_on_vercel(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setenv("GOOGLE_API_KEY", "AIzaSecretTestKey1234567890")
    monkeypatch.delenv("DATABASE_URL", raising=False)

    log_event(
        tmp_path / "copilot.jsonl",
        "message_in",
        customer_id="C-101",
        text="Key is AIzaSecretTestKey1234567890 phone 0300-1234567",
    )
    out = capsys.readouterr().out.strip()
    parsed = json.loads(out)
    assert parsed["event"] == "message_in"
    assert "AIzaSecretTestKey1234567890" not in out
    assert "0300-1234567" not in out
    assert "[API_KEY]" in parsed["text"]
