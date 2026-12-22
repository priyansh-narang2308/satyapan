"""Indonesian receipt amounts. "28.000", "28,000", "28 000" and "Rp 28.000,00" are all 28000."""
from __future__ import annotations

import re
from decimal import Decimal

FIGURE = re.compile(r"(?<![\d.,])(?:\d{1,3}(?:[ .,]\d{3})+(?:[.,]\d{1,2})?|\d+(?:[.,]\d{1,2})?)(?!\d|[.,]\d)")


def parse_receipt_amount(s) -> Decimal | None:
    """The one amount in the text. None if there is no amount, or more than one."""
    t = "" if s is None or isinstance(s, bool) else str(s)
    found = list(FIGURE.finditer(t))
    if len(found) != 1:
        return None
    m = found[0]
    fig = m.group(0).replace(" ", ",")
    dec = re.search(r"[.,](\d{1,2})$", fig)
    whole = re.sub(r"[.,]", "", fig[:dec.start()] if dec else fig)
    v = Decimal(f"{whole}.{dec.group(1)}" if dec else whole)
    return -v if re.search(r"[-−]\s*(?:rp\.?\s*)?$", t[:m.start()], re.I) else v
