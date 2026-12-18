"""Privacy checks for the QuickBasket support copilot.

Plain Python: no model, no network.
"""

from __future__ import annotations

import re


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
