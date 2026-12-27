"""ASGI entrypoint for deploying the QuickBasket FastAPI backend on Vercel."""

from __future__ import annotations

import os

from copilot.api import create_app

log_path = os.environ.get("LOG_PATH") or (
    "/tmp/copilot.jsonl" if os.environ.get("VERCEL") else "logs/copilot.jsonl"
)

app = create_app(log_path=log_path)
