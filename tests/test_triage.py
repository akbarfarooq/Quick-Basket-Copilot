"""Feature 6 triage tests (T6-a to T6-e).

One test per acceptance criterion. The fake model returns scripted
TicketTriage objects, so no test needs .env, Gemini or the network.
"""

from __future__ import annotations

from copilot.triage import TicketTriage, triage_message
from tests.fakes import FakeChatModel


def triage(text: str, result: TicketTriage) -> TicketTriage:
    """Run the triage with a fake model that returns the given result."""
    return triage_message(text, FakeChatModel(structured_outputs=[result]))


def test_T6a_english_order_ticket() -> None:
    result = triage(
        "Where is my order QB-1001?",
        TicketTriage(
            category="order_status",
            priority="normal",
            language="english",
            order_id="QB-1001",
            summary="Where is order QB-1001?",
            needs_human=False,
        ),
    )
    assert result.category == "order_status"
    assert result.order_id == "QB-1001"
    assert result.language == "english"
    assert result.needs_human is False
    assert 0 < len(result.summary) <= 120


def test_T6b_roman_urdu_order() -> None:
    result = triage(
        "Mera order QB-1001 kab aayega?",
        TicketTriage(
            category="order_status",
            priority="normal",
            language="roman_urdu",
            order_id="QB-1001",
            summary="Order QB-1001 kab aayega?",
            needs_human=False,
        ),
    )
    assert result.language == "roman_urdu"
    assert result.order_id == "QB-1001"


def test_T6c_urdu_and_mixed() -> None:
    urdu = triage(
        "میرا آرڈر کہاں ہے؟",
        TicketTriage(
            category="order_status",
            priority="normal",
            language="urdu",
            summary="Mera order kahan hai?",
            needs_human=False,
        ),
    )
    mixed = triage(
        "Where is my order, mera order kab aayega?",
        TicketTriage(
            category="order_status",
            priority="normal",
            language="mixed",
            summary="Where is my order?",
            needs_human=False,
        ),
    )
    assert urdu.language == "urdu"
    assert mixed.language == "mixed"


def test_T6d_order_id_from_the_message() -> None:
    result = triage(
        "My order QB-1001 is late",
        TicketTriage(
            category="order_status",
            priority="normal",
            language="english",
            order_id=None,
            summary="My order is late",
            needs_human=False,
        ),
    )
    assert result.order_id == "QB-1001"


def test_T6e_higher_priority_is_kept() -> None:
    result = triage(
        "my kettle is giving sparks",
        TicketTriage(
            category="product_question",
            priority="high",
            language="english",
            summary="Kettle sparks",
            needs_human=False,
        ),
    )
    assert result.priority == "urgent"
    assert result.needs_human is True
