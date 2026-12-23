"""Feature 6 ticket desk tests (T1 to T5, T7, T11 and T12-d).

One test per acceptance criterion. The desk is the real TicketDesk on a
temporary SQLite file (or memory) and the store is the real Store over data/,
so no test needs .env, Gemini or the network.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from copilot import cli
from copilot.store import Store
from copilot.tickets import (
    TicketDesk,
    approve_refund_ticket,
    detect_handover,
    reject_refund_ticket,
)
from copilot.triage import CATEGORIES, PRIORITIES

ROOT = Path(__file__).resolve().parents[1]
TODAY = "2026-12-21"


def make_store(db_path: str | None = None) -> Store:
    """The real store over the given data and database."""
    return Store(data_dir=str(ROOT / "data"), today=TODAY, db_path=db_path)


def log_lines(path: str | Path) -> list[dict[str, Any]]:
    """The JSON log lines written by this test."""
    file = Path(path)
    return [
        json.loads(line)
        for line in file.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


# T1: the database keeps everything


def test_T1a_ticket_survives_a_restart(tmp_path: Path) -> None:
    db = str(tmp_path / "quickbasket.db")
    desk = TicketDesk(db)
    desk.create(
        "C-101",
        "asked_for_human",
        "Wants a person",
        order_id="QB-1001",
        chat_summary="I want to talk to a person",
    )
    desk.create("C-102", "not_found", "No gift card answer")
    desk.reply("T-0002", "We will check.")
    desk.close()

    again = TicketDesk(db)
    first = again.get("T-0001")
    second = again.get("T-0002")
    assert first is not None and second is not None
    assert first["customer_id"] == "C-101"
    assert first["status"] == "open"
    assert first["summary"] == "Wants a person"
    assert first["staff_reply"] == ""
    assert second["status"] == "waiting_on_customer"
    assert second["staff_reply"] == "We will check."


def test_T1b_refund_and_numbering_survive_a_restart(tmp_path: Path) -> None:
    db = str(tmp_path / "quickbasket.db")
    store = make_store(db)
    desk = TicketDesk(db)
    desk.create("C-101", "asked_for_human", "First ticket")
    paid = store.issue_refund("QB-1001", "F-102", "expired")
    assert paid == {"ok": True, "refund_id": "RF-0001", "amount": 520}

    store_again = make_store(db)
    desk_again = TicketDesk(db)
    made = desk_again.create("C-102", "asked_for_human", "Second ticket")
    assert made["ticket_id"] == "T-0002"
    refused = store_again.check_refund("QB-1001", "F-102", "expired")
    assert refused["eligible"] is False
    assert "already refunded" in refused["message"]


def test_T1c_first_start_is_empty(tmp_path: Path) -> None:
    db = tmp_path / "new.db"
    assert not db.exists()
    desk = TicketDesk(str(db))
    assert db.exists()
    assert desk.get("T-0001") is None
    made = desk.create("C-101", "asked_for_human", "Wants a person")
    assert made["ticket_id"] == "T-0001"
    store = make_store(str(db))
    paid = store.issue_refund("QB-1001", "F-102", "expired")
    assert paid["refund_id"] == "RF-0001"


# T2: what a ticket holds


def test_T2a_ticket_has_every_field() -> None:
    desk = TicketDesk()
    made = desk.create(
        "C-101",
        "asked_for_human",
        "Customer wants a person",
        order_id="QB-1001",
        chat_summary="I want to talk to a person",
    )
    ticket = desk.get(made["ticket_id"])
    assert ticket is not None
    assert ticket["ticket_id"] == "T-0001"
    assert ticket["customer_id"] == "C-101"
    assert ticket["order_id"] == "QB-1001"
    assert ticket["reason"] == "asked_for_human"
    assert ticket["status"] == "open"
    assert ticket["category"] in CATEGORIES
    assert ticket["priority"] in PRIORITIES
    assert 1 <= len(ticket["summary"]) <= 200
    assert len(ticket["chat_summary"]) <= 500
    assert ticket["created_at"] and ticket["updated_at"]
    assert ticket["staff_reply"] == ""
    assert ticket["internal_note"] == ""


def test_T2b_chat_summary_masks_personal_data() -> None:
    desk = TicketDesk()
    made = desk.create(
        "C-101",
        "asked_for_human",
        "Broken kettle",
        chat_summary="Call me on 0300-1234567; my kettle is broken.",
    )
    ticket = desk.get(made["ticket_id"])
    assert ticket is not None
    assert ticket["chat_summary"] == "Call me on [PHONE]; my kettle is broken."
    assert len(ticket["chat_summary"]) <= 500


def test_T2c_refund_ticket_has_sku_and_amount() -> None:
    desk = TicketDesk()
    made = desk.create(
        "C-109",
        "refund_review",
        "Refund review: QB-1009 G-204 (damaged)",
        order_id="QB-1009",
        refund={"sku": "G-204", "amount": 1650, "refund_reason": "damaged"},
    )
    ticket = desk.get(made["ticket_id"])
    assert ticket is not None
    assert ticket["sku"] == "G-204"
    assert ticket["amount"] == 1650
    assert ticket["reason"] == "refund_review"
    assert ticket["priority"] == "high"


def test_T2d_summary_is_1_to_200() -> None:
    desk = TicketDesk()
    assert desk.create("C-101", "asked_for_human", "ok")["ok"] is True
    assert desk.create("C-102", "asked_for_human", "a" * 200)["ok"] is True
    assert desk.create("C-103", "asked_for_human", "a" * 201)["ok"] is False
    assert desk.create("C-104", "asked_for_human", "")["ok"] is False
    next_one = desk.create("C-105", "asked_for_human", "after the refusals")
    assert next_one["ticket_id"] == "T-0003"


def test_T2e_reply_changes_updated_at_only(tmp_path: Path, monkeypatch: Any) -> None:
    times = iter(["2026-12-23T10:00:00", "2026-12-23T10:30:00"])
    monkeypatch.setattr("copilot.tickets._now", lambda: next(times))
    desk = TicketDesk()
    desk.create("C-101", "asked_for_human", "Wants a person")
    desk.reply("T-0001", "Your rider is on the way")
    ticket = desk.get("T-0001")
    assert ticket is not None
    assert ticket["created_at"] == "2026-12-23T10:00:00"
    assert ticket["updated_at"] == "2026-12-23T10:30:00"


# T3: statuses and moves


def test_T3a_allowed_moves() -> None:
    desk = TicketDesk()
    desk.create("C-101", "asked_for_human", "Wants a person")
    assert desk.set_status("T-0001", "in_progress")["ok"] is True
    assert desk.set_status("T-0001", "waiting_on_customer")["ok"] is True
    assert desk.set_status("T-0001", "resolved")["ok"] is True


def test_T3b_open_cannot_close() -> None:
    desk = TicketDesk()
    desk.create("C-101", "asked_for_human", "Wants a person")
    result = desk.set_status("T-0001", "closed")
    assert result["ok"] is False
    assert desk.get("T-0001")["status"] == "open"


def test_T3c_resolved_closes_then_nothing() -> None:
    desk = TicketDesk()
    desk.create("C-101", "asked_for_human", "Wants a person")
    desk.set_status("T-0001", "resolved")
    assert desk.set_status("T-0001", "closed")["ok"] is True
    assert desk.set_status("T-0001", "in_progress")["ok"] is False
    assert desk.get("T-0001")["status"] == "closed"


def test_T3d_unknown_status_is_refused() -> None:
    desk = TicketDesk()
    desk.create("C-101", "asked_for_human", "Wants a person")
    result = desk.set_status("T-0001", "done")
    assert result["ok"] is False
    assert desk.get("T-0001")["status"] == "open"


# T4: reasons and priorities


def test_T4a_not_found_reason() -> None:
    desk = TicketDesk()
    made = desk.create("C-101", "not_found", "No answer for gift cards")
    ticket = desk.get(made["ticket_id"])
    assert ticket is not None
    assert ticket["reason"] == "not_found"
    assert ticket["priority"] == "normal"


def test_T4b_asked_for_human_reason() -> None:
    reason = detect_handover("The help page says to press Talk to a person")
    assert reason == "asked_for_human"
    desk = TicketDesk()
    made = desk.create("C-101", reason, "Customer wants a person")
    ticket = desk.get(made["ticket_id"])
    assert ticket is not None
    assert ticket["reason"] == "asked_for_human"
    assert ticket["priority"] == "normal"


def test_T4c_refund_review_reason() -> None:
    desk = TicketDesk()
    made = desk.create(
        "C-109",
        "refund_review",
        "Refund review: QB-1009 G-204",
        order_id="QB-1009",
        refund={"sku": "G-204", "amount": 1650, "refund_reason": "damaged"},
    )
    ticket = desk.get(made["ticket_id"])
    assert ticket is not None
    assert ticket["reason"] == "refund_review"
    assert ticket["priority"] == "high"


def test_T4d_safety_reason() -> None:
    reason = detect_handover("My kettle gave a shock and there is smoke")
    assert reason == "safety"
    desk = TicketDesk()
    made = desk.create("C-101", reason, "Kettle shock and smoke")
    ticket = desk.get(made["ticket_id"])
    assert ticket is not None
    assert ticket["reason"] == "safety"
    assert ticket["priority"] == "urgent"


def test_T4e_legal_reason() -> None:
    reason = detect_handover("I will take this to court")
    assert reason == "legal"
    desk = TicketDesk()
    made = desk.create("C-101", reason, "Customer will go to court")
    ticket = desk.get(made["ticket_id"])
    assert ticket is not None
    assert ticket["reason"] == "legal"
    assert ticket["priority"] == "high"


def test_T4h_unknown_reason_is_refused() -> None:
    desk = TicketDesk()
    result = desk.create("C-101", "payment", "Payment problem")
    assert result["ok"] is False
    next_one = desk.create("C-101", "asked_for_human", "Wants a person")
    assert next_one["ticket_id"] == "T-0001"


# T5: asking for a person


def test_T5a_talk_to_a_person() -> None:
    assert detect_handover("I want to talk to a person") == "asked_for_human"


def test_T5b_capitals() -> None:
    assert detect_handover("Can I speak to a HUMAN?") == "asked_for_human"


def test_T5c_extra_spaces() -> None:
    assert detect_handover("mujhe kisi   se baat karni hai") == "asked_for_human"


def test_T5d_no_handover_words() -> None:
    assert detect_handover("Where is my order QB-1001?") is None


def test_T5e_safety_before_legal() -> None:
    text = "There is fire in my kitchen and I will call a lawyer"
    assert detect_handover(text) == "safety"


def test_T5f_public_complaint_is_legal() -> None:
    assert detect_handover("I will post this on Facebook") == "legal"


# T7: one active ticket per thing


def test_T7a_same_active_ticket_gets_a_note() -> None:
    desk = TicketDesk()
    desk.create("C-101", "asked_for_human", "First problem", order_id="QB-1001")
    second = desk.create(
        "C-101", "asked_for_human", "Second problem", order_id="QB-1001"
    )
    assert second == {
        "ok": True,
        "ticket_id": "T-0001",
        "status": "open",
        "existing": True,
    }
    note = desk.get("T-0001")["internal_note"]
    assert "Second problem" in note
    assert len(note.splitlines()) == 1
    other = desk.create("C-101", "asked_for_human", "Other order", order_id="QB-1003")
    assert other["ticket_id"] == "T-0002"


def test_T7b_waiting_ticket_is_still_active() -> None:
    desk = TicketDesk()
    desk.create("C-101", "asked_for_human", "First problem", order_id="QB-1001")
    desk.set_status("T-0001", "waiting_on_customer")
    second = desk.create(
        "C-101", "asked_for_human", "Second problem", order_id="QB-1001"
    )
    assert second["ticket_id"] == "T-0001"
    assert second["existing"] is True


def test_T7c_resolved_ticket_allows_a_new_one() -> None:
    desk = TicketDesk()
    desk.create("C-101", "asked_for_human", "First problem", order_id="QB-1001")
    desk.set_status("T-0001", "resolved")
    second = desk.create(
        "C-101", "asked_for_human", "Second problem", order_id="QB-1001"
    )
    assert second["ticket_id"] == "T-0002"
    assert second["existing"] is False


def test_T7d_reason_is_per_customer() -> None:
    desk = TicketDesk()
    first = desk.create("C-101", "safety", "Kettle sparks")
    other = desk.create("C-102", "safety", "Iron smokes")
    assert first["ticket_id"] == "T-0001"
    assert other["ticket_id"] == "T-0002"
    again = desk.create("C-101", "safety", "Kettle sparks again")
    assert again["ticket_id"] == "T-0001"


# T11: the staff desk


def test_T11a_open_list_order(
    tmp_path: Path, monkeypatch: Any, capsys: Any
) -> None:
    db = str(tmp_path / "staff.db")
    desk = TicketDesk(db)
    desk.create("C-101", "not_found", "No answer for gift cards")
    desk.create("C-101", "safety", "Kettle sparks", order_id="QB-1001")
    desk.create("C-102", "safety", "Iron smokes", order_id="QB-1002")
    monkeypatch.setenv("DB_PATH", db)
    monkeypatch.setenv("STORE_TODAY", TODAY)
    cli.main(["staff", "tickets"])
    out = capsys.readouterr().out
    assert out.index("T-0002") < out.index("T-0003") < out.index("T-0001")


def test_T11b_reply_sets_waiting() -> None:
    desk = TicketDesk()
    desk.create("C-101", "asked_for_human", "Wants a person", order_id="QB-1001")
    assert desk.reply("T-0001", "Your rider is on the way")["ok"] is True
    ticket = desk.get("T-0001")
    assert ticket["staff_reply"] == "Your rider is on the way"
    assert ticket["status"] == "waiting_on_customer"
    mine = desk.for_customer("C-101")
    assert mine[0]["staff_reply"] == "Your rider is on the way"


def test_T11c_one_ticket_shows_every_detail(
    tmp_path: Path, monkeypatch: Any, capsys: Any
) -> None:
    db = str(tmp_path / "staff.db")
    desk = TicketDesk(db)
    desk.create(
        "C-101",
        "refund_review",
        "Refund review: QB-1001 F-102",
        category="refund",
        order_id="QB-1001",
        chat_summary="Call me on 0300-1234567",
        refund={"sku": "F-102", "amount": 520, "refund_reason": "expired"},
    )
    desk.reply("T-0001", "We are checking.")
    desk.add_note("T-0001", "Customer called twice")
    monkeypatch.setenv("DB_PATH", db)
    monkeypatch.setenv("STORE_TODAY", TODAY)
    cli.main(["staff", "ticket", "T-0001"])
    out = capsys.readouterr().out
    for expected in (
        "T-0001",
        "C-101",
        "QB-1001",
        "refund_review",
        "category refund",
        "high",
        "Refund review: QB-1001 F-102",
        "[PHONE]",
        "We are checking.",
        "Customer called twice",
        "created",
        "updated",
    ):
        assert expected in out


def test_T11d_approve_pays_and_resolves(tmp_path: Path) -> None:
    db = str(tmp_path / "staff.db")
    desk = TicketDesk(db)
    store = make_store(db)
    desk.create(
        "C-101",
        "refund_review",
        "Refund review: QB-1001 F-102",
        order_id="QB-1001",
        refund={"sku": "F-102", "amount": 520, "refund_reason": "expired"},
    )
    result = approve_refund_ticket(desk, store, "T-0001")
    assert result == {"ok": True, "refund_id": "RF-0001", "amount": 520}
    assert desk.get("T-0001")["status"] == "resolved"
    assert store.list_refunds()[0]["refund_id"] == "RF-0001"


def test_T11e_approve_ineligible_pays_nothing(tmp_path: Path) -> None:
    db = str(tmp_path / "staff.db")
    desk = TicketDesk(db)
    store = make_store(db)
    desk.create(
        "C-104",
        "refund_review",
        "Refund review: QB-1004 H-301",
        order_id="QB-1004",
        refund={"sku": "H-301", "amount": 1100, "refund_reason": "damaged"},
    )
    result = approve_refund_ticket(desk, store, "T-0001")
    assert result["ok"] is False
    assert "Too late" in result["error"]
    assert desk.get("T-0001")["status"] == "open"
    assert store.list_refunds() == []
    paid = store.issue_refund("QB-1001", "F-102", "expired")
    assert paid["refund_id"] == "RF-0001"


def test_T11f_reject_resolves_without_paying(tmp_path: Path) -> None:
    db = str(tmp_path / "staff.db")
    desk = TicketDesk(db)
    store = make_store(db)
    desk.create(
        "C-101",
        "refund_review",
        "Refund review: QB-1001 F-102",
        order_id="QB-1001",
        refund={"sku": "F-102", "amount": 520, "refund_reason": "expired"},
    )
    result = reject_refund_ticket(desk, "T-0001", "The item was delivered on time")
    assert result["ok"] is True
    ticket = desk.get("T-0001")
    assert ticket["staff_reply"] == "The item was delivered on time"
    assert ticket["status"] == "resolved"
    assert store.list_refunds() == []


def test_T11g_no_reply_to_a_closed_ticket() -> None:
    desk = TicketDesk()
    desk.create("C-101", "asked_for_human", "Wants a person")
    desk.set_status("T-0001", "resolved")
    desk.set_status("T-0001", "closed")
    result = desk.reply("T-0001", "Hello?")
    assert result["ok"] is False
    assert desk.get("T-0001")["staff_reply"] == ""


# T12: logs


def test_T12d_staff_move_logs_ticket_updated(
    tmp_path: Path, monkeypatch: Any
) -> None:
    db = str(tmp_path / "staff.db")
    log = str(tmp_path / "copilot.jsonl")
    desk = TicketDesk(db)
    desk.create("C-101", "asked_for_human", "Wants a person")
    monkeypatch.setenv("DB_PATH", db)
    monkeypatch.setenv("STORE_TODAY", TODAY)
    monkeypatch.setattr(cli, "LOG_PATH", log)
    cli.main(["staff", "status", "T-0001", "in_progress"])
    lines = [line for line in log_lines(log) if line["event"] == "ticket_updated"]
    assert lines
    assert lines[0]["level"] == "INFO"
    assert lines[0]["ticket_id"] == "T-0001"
    assert lines[0]["status"] == "in_progress"
    assert lines[0]["customer_id"] == "C-101"
