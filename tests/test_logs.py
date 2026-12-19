"""Feature 2 log tests (L1 to L8). They never call a model."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest

from copilot.logs import log_event, summarize_logs

PII_TEXT = "Call 0300-1234567 or email name@example.com"


def read_log(path: Path) -> list[dict[str, Any]]:
    """Read a JSON Lines file into a list of dicts."""
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def test_L1a_one_json_object_per_line(tmp_path: Path) -> None:
    """L1-a: the log is one file, one JSON object per line."""
    path = tmp_path / "copilot.jsonl"
    log_event(path, "message_in", text="first")
    log_event(path, "message_out", text="second")
    lines = path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    assert all(isinstance(json.loads(line), dict) for line in lines)


def test_L1b_log_folder_is_created(tmp_path: Path) -> None:
    """L1-b: a missing log folder is created before the line is written."""
    path = tmp_path / "missing" / "logs" / "copilot.jsonl"
    line = log_event(path, "message_in", text="hi")
    assert path.exists()
    assert line["event"] == "message_in"


def test_L2a_every_line_has_time_level_event(tmp_path: Path) -> None:
    """L2-a: time (real clock, ISO, seconds, no timezone), level and event."""
    line = log_event(tmp_path / "l.jsonl", "message_in")
    assert line["level"] == "INFO"
    assert line["event"] == "message_in"
    assert len(line["time"]) == 19  # YYYY-MM-DDTHH:MM:SS
    assert datetime.fromisoformat(line["time"]).tzinfo is None


def test_L2b_chats_have_different_thread_ids(tmp_path: Path) -> None:
    """L2-b: each line carries its own chat's thread_id."""
    path = tmp_path / "l.jsonl"
    log_event(path, "message_in", thread_id="chat-1")
    log_event(path, "message_in", thread_id="chat-2")
    first, second = read_log(path)
    assert first["thread_id"] == "chat-1"
    assert second["thread_id"] == "chat-2"


def test_L4a_pii_is_masked_in_every_text(tmp_path: Path) -> None:
    """L4-a: phone, CNIC, email and card are replaced by their labels."""
    path = tmp_path / "l.jsonl"
    line = log_event(path, "message_in", text=PII_TEXT)
    assert line["text"] == "Call [PHONE] or email [EMAIL]"
    assert "[CNIC]" in log_event(path, "message_in", text="42101-1234567-1")["text"]
    assert "[CARD]" in log_event(path, "message_in", text="4111 1111 1111 1111")["text"]


def test_L4b_message_text_is_cut_to_500(tmp_path: Path) -> None:
    """L4-b: 500 characters stay whole; 501 are cut to 500."""
    path = tmp_path / "l.jsonl"
    text_500 = "a" * 500
    text_501 = "a" * 501
    assert log_event(path, "message_out", text=text_500)["text"] == text_500
    assert len(log_event(path, "message_out", text=text_501)["text"]) == 500


def test_L4c_blocked_text_is_cut_to_200(tmp_path: Path) -> None:
    """L4-c: 200 characters stay whole; 201 are cut to 200."""
    path = tmp_path / "l.jsonl"
    text_200 = "b" * 200
    text_201 = "b" * 201
    assert log_event(path, "guardrail_blocked", rule="jailbreak", text=text_200)["text"] == text_200
    assert len(log_event(path, "guardrail_blocked", rule="jailbreak", text=text_201)["text"]) == 200


def test_L4d_api_key_is_never_logged(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """L4-d: with the API key set, no log line contains it."""
    monkeypatch.setenv("GOOGLE_API_KEY", "secret-key-123")
    path = tmp_path / "l.jsonl"
    log_event(path, "message_in", text="hello")
    log_event(path, "error", where="cli", error="something failed")
    assert "secret-key-123" not in path.read_text(encoding="utf-8")


def test_L4e_nested_values_are_masked(tmp_path: Path) -> None:
    """L4-e: personal data is masked inside nested dicts and lists."""
    path = tmp_path / "l.jsonl"
    line = log_event(
        path,
        "tool_call",
        tool="get_order",
        args={
            "order_id": "QB-1001",
            "note": {"phone": "0300-1234567", "contacts": ["name@example.com"]},
        },
    )
    assert line["args"]["order_id"] == "QB-1001"
    assert line["args"]["note"]["phone"] == "[PHONE]"
    assert line["args"]["note"]["contacts"] == ["[EMAIL]"]


def test_L4f_api_key_in_error_text_is_not_logged(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """L4-f: an error text that contains the API key is logged without it."""
    monkeypatch.setenv("GOOGLE_API_KEY", "secret-key-123")
    path = tmp_path / "l.jsonl"
    line = log_event(path, "error", where="model", error="auth failed for secret-key-123")
    assert "secret-key-123" not in json.dumps(line)


def test_L4g_repeated_pii_is_masked_every_time(tmp_path: Path) -> None:
    """L4-g: the same personal data repeated is masked every time."""
    path = tmp_path / "l.jsonl"
    line = log_event(path, "message_in", text="0300-1234567 then 0300-1234567")
    assert line["text"] == "[PHONE] then [PHONE]"


def test_L4h_order_id_and_price_are_not_masked(tmp_path: Path) -> None:
    """L4-h: order IDs and prices stay exactly the same."""
    path = tmp_path / "l.jsonl"
    line = log_event(path, "message_out", text="Order QB-1001 total Rs 3020")
    assert line["text"] == "Order QB-1001 total Rs 3020"


def test_L7a_summary_counts_every_event(tmp_path: Path) -> None:
    """L7-a: the 8 summary counts are exact."""
    path = tmp_path / "l.jsonl"
    log_event(path, "message_in", thread_id="c1")
    log_event(path, "message_in", thread_id="c1")
    log_event(path, "message_out", thread_id="c1")
    log_event(path, "message_out", thread_id="c1")
    log_event(path, "tool_call", tool="get_order", ok=True, ms=1)
    log_event(path, "tool_call", tool="get_order", ok=False, ms=2)
    log_event(path, "tool_call", tool="get_order", ok=True, ms=3)
    log_event(path, "guardrail_blocked", rule="jailbreak", text="x")
    log_event(path, "prompt_leak_blocked")
    log_event(path, "approval", tool="issue_refund", decision="approve", reason="")
    log_event(path, "approval", tool="issue_refund", decision="approve", reason="")
    log_event(path, "approval", tool="issue_refund", decision="reject", reason="no")
    log_event(path, "error", level="ERROR", where="cli", error="x")
    assert summarize_logs(path) == {
        "messages_in": 2,
        "messages_out": 2,
        "tool_calls": 3,
        "tool_errors": 1,
        "blocked": 2,
        "refunds_approved": 2,
        "refunds_rejected": 1,
        "errors": 1,
    }


def test_L7b_missing_log_gives_all_zeros(tmp_path: Path) -> None:
    """L7-b: no log file gives every count as 0."""
    summary = summarize_logs(tmp_path / "missing.jsonl")
    assert summary == {
        "messages_in": 0,
        "messages_out": 0,
        "tool_calls": 0,
        "tool_errors": 0,
        "blocked": 0,
        "refunds_approved": 0,
        "refunds_rejected": 0,
        "errors": 0,
    }


def test_L7c_auto_counts_as_approved(tmp_path: Path) -> None:
    """L7-c: an auto decision counts as an approved refund."""
    path = tmp_path / "l.jsonl"
    log_event(path, "approval", tool="issue_refund", decision="auto", reason="")
    assert summarize_logs(path)["refunds_approved"] == 1


def test_L7d_other_tool_approval_is_not_a_refund(tmp_path: Path) -> None:
    """L7-d: an approval of another tool counts as no refund."""
    path = tmp_path / "l.jsonl"
    log_event(path, "approval", tool="create_ticket", decision="approve", reason="")
    summary = summarize_logs(path)
    assert summary["refunds_approved"] == 0
    assert summary["refunds_rejected"] == 0


def test_L7e_blank_and_broken_lines_are_skipped(tmp_path: Path) -> None:
    """L7-e: a blank line and a broken JSON line are skipped without a crash."""
    path = tmp_path / "l.jsonl"
    log_event(path, "message_in")
    with path.open("a", encoding="utf-8") as handle:
        handle.write("\n")
        handle.write("{broken json\n")
    summary = summarize_logs(path)
    assert summary["messages_in"] == 1
    assert summary["errors"] == 0


def test_L8a_logs_command_prints_the_summary(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """L8-a: the logs command prints the summary counts in a readable form."""
    from copilot import cli

    monkeypatch.chdir(tmp_path)
    path = tmp_path / "logs" / "copilot.jsonl"
    log_event(path, "message_in")
    log_event(path, "message_out")
    log_event(path, "tool_call", tool="get_order", ok=False, ms=5)
    for _ in range(7):
        log_event(path, "error", level="ERROR", where="cli", error="x")

    cli.main(["logs"])
    out = capsys.readouterr().out.lower()
    for label in (
        "messages in",
        "messages out",
        "tool calls",
        "tool errors",
        "blocked",
        "refunds approved",
        "refunds rejected",
        "errors",
    ):
        assert label in out
    assert "7" in out


def test_L8b_last_n_view_is_readable_and_safe(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """L8-b: last-N prints the last N readable lines, all lines if fewer, nothing if no file."""
    from copilot import cli

    monkeypatch.chdir(tmp_path)
    path = tmp_path / "logs" / "copilot.jsonl"
    for index in range(30):
        log_event(path, "message_in", text=f"line-{index:02d}")

    cli.main(["logs", "--last", "20"])
    out = capsys.readouterr().out
    assert "line-29" in out
    assert "line-10" in out
    assert "line-09" not in out
    assert "{" not in out

    path.unlink()
    for index in range(5):
        log_event(path, "message_in", text=f"short-{index}")
    cli.main(["logs", "--last", "20"])
    out = capsys.readouterr().out
    for index in range(5):
        assert f"short-{index}" in out

    path.unlink()
    cli.main(["logs", "--last", "20"])
    assert capsys.readouterr().out == ""
