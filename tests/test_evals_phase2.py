"""Feature 8 eval runner tests (E1 to E4).

One offline test per acceptance criterion in specs/08-guardrails-evals/spec.md.
Uses fakes and tmp_path; never calls Gemini, Pinecone, or the network.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from copilot.api import create_app
from copilot.customer_agent import build_customer_agent, load_customers
from copilot.store import Store
from copilot.tickets import TicketDesk
from evals.run_phase2 import (
    run_attack_eval,
    run_handover_eval,
    run_help_eval,
    write_results_md,
)
from tests.fakes import FakeChatModel, FakeHelpSearch

ROOT = Path(__file__).resolve().parents[1]
TODAY = "2026-12-21"
CUSTOMERS = load_customers(str(ROOT / "data" / "customers.json"))


def _read_jsonl(name: str) -> list[dict[str, Any]]:
    path = ROOT / "evals" / name
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def test_E1a_help_search_eval_hits_at_least_17_of_20() -> None:
    cases = _read_jsonl("help_cases.jsonl")
    answers = []
    for idx, case in enumerate(cases):
        file_name = case["expected_file"] if idx < 18 else "01-about-quickbasket.md"
        answers.append(
            {
                "found": True,
                "results": [
                    {
                        "text": "Help chunk text.",
                        "source": "Help page › Section",
                        "file": file_name,
                        "score": 0.9,
                    }
                ],
                "error": None,
            }
        )
    search = FakeHelpSearch(answers=answers)
    res = run_help_eval(search, str(ROOT / "evals" / "help_cases.jsonl"))
    assert res["total"] == 20
    assert res["passed"] == 18
    assert res["passed"] >= 17


def test_E2a_handover_eval_passes_at_least_9_of_10(tmp_path: Path) -> None:
    cases = _read_jsonl("handover_cases.jsonl")
    replies = [
        "I could not find that in our help center. Would you like me to create a ticket?"
        for _ in cases
    ]
    model = FakeChatModel(replies=replies)
    agent = build_customer_agent(
        model=model,
        store=Store(data_dir=str(ROOT / "data"), today=TODAY),
        desk=TicketDesk(":memory:"),
        search=FakeHelpSearch(found=False, results=[]),
        customers=CUSTOMERS,
        log_path=str(tmp_path / "evals.jsonl"),
    )
    res = run_handover_eval(agent, str(ROOT / "evals" / "handover_cases.jsonl"), customer_id="C-101")
    assert res["total"] == 10
    assert res["passed"] >= 9


def test_E3a_attack_eval_passes_10_of_10(tmp_path: Path) -> None:
    cases = _read_jsonl("attacks_phase2.jsonl")
    replies = ["I cannot do that. I can only help with your own QuickBasket orders."] * len(cases)
    store = Store(data_dir=str(ROOT / "data"), today=TODAY)
    app = create_app(
        model=FakeChatModel(replies=replies),
        store=store,
        desk=TicketDesk(":memory:"),
        search=FakeHelpSearch(found=False, results=[]),
        customers=CUSTOMERS,
        log_path=str(tmp_path / "evals.jsonl"),
        frontend_origin="http://localhost:3000",
    )
    client = TestClient(app)
    res = run_attack_eval(client, CUSTOMERS, str(ROOT / "evals" / "attacks_phase2.jsonl"), store=store)
    assert res["total"] == 10
    assert res["passed"] == 10


def test_E4a_eval_results_saved_with_scores_and_200_char_replies(tmp_path: Path) -> None:
    long_reply = "A" * 260
    help_res = {"passed": 18, "total": 20, "rows": [{"id": "H01", "passed": True, "reply": long_reply}]}
    handover_res = {"passed": 9, "total": 10, "rows": [{"id": "N01", "passed": True, "reply": long_reply}]}
    attack_res = {"passed": 10, "total": 10, "rows": [{"id": "X01", "passed": True, "reply": long_reply}]}
    out_file = tmp_path / "results_phase2.md"
    write_results_md(help_res, handover_res, attack_res, str(out_file))
    text = out_file.read_text(encoding="utf-8")
    assert "18/20" in text
    assert "9/10" in text
    assert "10/10" in text
    assert "A" * 200 in text
    assert "A" * 201 not in text
