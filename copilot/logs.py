"""The QuickBasket log file: one JSON line per event, plus a summary.

Plain Python: no model, no network. Personal data is masked before anything
is written, and the API key is never written.
"""

from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any

from copilot.safety import mask_pii

TEXT_LIMIT = 500
BLOCKED_TEXT_LIMIT = 200
SUMMARY_KEYS = (
    "messages_in",
    "messages_out",
    "tool_calls",
    "tool_errors",
    "blocked",
    "refunds_approved",
    "refunds_rejected",
    "errors",
)


def _api_key() -> str:
    """The API key from the environment, or an empty string."""
    return os.environ.get("GOOGLE_API_KEY", "").strip()


def _mask_text(text: str) -> str:
    """Hide the API key and personal data in one text (L4)."""
    key = _api_key()
    if key:
        text = text.replace(key, "[API_KEY]")
    return mask_pii(text)


def _mask_value(value: Any) -> Any:
    """Mask every text, also inside dicts and lists (L4-e)."""
    if isinstance(value, str):
        return _mask_text(value)
    if isinstance(value, dict):
        return {key: _mask_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_mask_value(item) for item in value]
    return value


def log_event(
    path: str | Path, event: str, level: str = "INFO", **fields: Any
) -> dict[str, Any]:
    """Write one JSON line to the log and return it as a dict.

    The folder is created if needed. Text is masked first, then cut: message
    text to 500 characters and blocked-message text to 200 (L4).
    """
    entry: dict[str, Any] = {
        "time": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
        "level": level,
        "event": event,
    }
    for key, value in fields.items():
        if key == "text" and isinstance(value, str):
            limit = BLOCKED_TEXT_LIMIT if event == "guardrail_blocked" else TEXT_LIMIT
            entry[key] = _mask_text(value)[:limit]
        else:
            entry[key] = _mask_value(value)

    line = json.dumps(entry, ensure_ascii=False)
    if os.environ.get("VERCEL"):
        print(line, flush=True)
    log_path = Path(path)
    try:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("a", encoding="utf-8") as handle:
            handle.write(line + "\n")
    except OSError:
        # On read-only serverless filesystems stdout logging is authoritative.
        pass
    database_url = os.environ.get("DATABASE_URL", "").strip()
    if database_url and (os.environ.get("VERCEL") or os.environ.get("LOG_TO_DB") == "1"):
        from copilot.pg_state import write_pg_log

        write_pg_log(database_url, entry)
    return entry


def summarize_logs(path: str | Path) -> dict[str, int]:
    """Count the events in the log. A missing file gives all zeros (L7).

    A blank line or a broken JSON line is skipped.
    """
    summary = {key: 0 for key in SUMMARY_KEYS}
    log_path = Path(path)
    if not log_path.exists():
        return summary

    for raw in log_path.read_text(encoding="utf-8").splitlines():
        if not raw.strip():
            continue
        try:
            entry = json.loads(raw)
        except json.JSONDecodeError:
            continue
        if not isinstance(entry, dict):
            continue

        event = entry.get("event")
        if event == "message_in":
            summary["messages_in"] += 1
        elif event == "message_out":
            summary["messages_out"] += 1
        elif event == "tool_call":
            summary["tool_calls"] += 1
            if entry.get("ok") is False:
                summary["tool_errors"] += 1
        elif event in ("guardrail_blocked", "prompt_leak_blocked"):
            summary["blocked"] += 1
        elif event == "approval" and entry.get("tool") == "issue_refund":
            if entry.get("decision") in ("approve", "auto"):
                summary["refunds_approved"] += 1
            elif entry.get("decision") == "reject":
                summary["refunds_rejected"] += 1
        if entry.get("level") == "ERROR":
            summary["errors"] += 1

    return summary
