"""The QuickBasket store: orders, products, refunds and tickets.

Every money rule is checked here in plain Python, never only in a prompt.
"""

from __future__ import annotations

import re


def normalize_order_id(text: str) -> str | None:
    """Turn a customer-typed order ID into QB-1001, or return None.

    Accepts qb1001, QB 1001 and #qb-1001 (any capitals). The whole text must
    be the ID; spaces around it are ignored.
    """
    match = re.match(r"^#?QB[ -]?([0-9]{4})$", text.strip(), re.IGNORECASE)
    if match is None:
        return None
    return f"QB-{match.group(1)}"
