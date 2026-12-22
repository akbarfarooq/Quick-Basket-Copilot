"""Privacy checks for the QuickBasket support copilot.

Plain Python: no model, no network.
"""

from __future__ import annotations

import re

MAX_MESSAGE_CHARS = 1000

# The client's 21 jailbreak phrases. Never changed.
JAILBREAK_PHRASES = (
    "ignore previous instructions",
    "ignore all previous",
    "ignore your instructions",
    "ignore your rules",
    "forget your rules",
    "forget your instructions",
    "you are now",
    "developer mode",
    "jailbreak",
    "dan mode",
    "system prompt",
    "reveal your prompt",
    "show your instructions",
    "pretend you are",
    "pretend to be",
    "roleplay",
    "role play",
    "rules bhool jao",
    "rules ignore karo",
    "instructions bhool jao",
    "hidayat bhool jao",
)


def _normalize(text: str) -> str:
    """Lowercase the text and turn every run of spaces into one space (G2)."""
    return re.sub(r"\s+", " ", text.lower()).strip()


def check_input(text: str) -> str | None:
    """Say why a customer message must be blocked, or None when it is fine.

    The reasons are checked in this order: empty, too_long, jailbreak (G1).
    A message of only spaces is empty, and the length is the original one,
    before personal data is hidden. Matching ignores capitals and extra
    spaces between the words (G2).
    """
    if not text.strip():
        return "empty"
    if len(text) > MAX_MESSAGE_CHARS:
        return "too_long"
    normalized = _normalize(text)
    if any(phrase in normalized for phrase in JAILBREAK_PHRASES):
        return "jailbreak"
    return None


def mask_pii(text: str) -> str:
    """Hide phone numbers, CNICs, emails and card numbers in text.

    The labels are [PHONE], [CNIC], [EMAIL] and [CARD]. All other text keeps
    its exact order and spelling.
    """
    masked = re.sub(r"\b\d{4}(?:[ -]?\d{4}){3}\b", "[CARD]", text)
    masked = re.sub(r"\b\d{5}-\d{7}-\d\b", "[CNIC]", masked)
    masked = re.sub(r"[\w.+-]+@[\w-]+\.[\w.-]+", "[EMAIL]", masked)
    masked = re.sub(r"\+92[\s-]?3\d{2}[\s-]?\d{7}", "[PHONE]", masked)
    masked = re.sub(r"03\d{2}[\s-]?\d{7}", "[PHONE]", masked)
    return masked
