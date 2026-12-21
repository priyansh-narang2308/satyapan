"""Amount normalisation: figures ("₹ 1,23,456.50", "Rs.1.2 lakh") and Indian-English words
("Rupees One Lakh Twenty Three Thousand Four Hundred Fifty Six and Fifty Paise Only")."""
from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

PAISE = Decimal("0.01")


def D(x) -> Decimal:
    """Exact decimal from str/int/Decimal (floats go through repr to avoid binary artefacts)."""
    return x if isinstance(x, Decimal) else Decimal(str(x))


def q2(x) -> Decimal:
    return D(x).quantize(PAISE, rounding=ROUND_HALF_UP)

_UNITS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
    "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
    "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20, "thirty": 30,
    "forty": 40, "fourty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
}
_SCALES = {"hundred": 100, "thousand": 1_000, "lakh": 100_000, "lakhs": 100_000, "lac": 100_000,
           "lacs": 100_000, "crore": 10_000_000, "crores": 10_000_000, "million": 1_000_000}


def parse_figure(s) -> Decimal | None:
    if s is None or isinstance(s, bool):
        return None
    if isinstance(s, (int, float, Decimal)):
        return D(s)
    t = str(s).strip().lower()
    if not t or t in {"null", "none", "n/a", "na", "-"}:
        return None
    mult = 1
    if re.search(r"\b(lakh|lac)s?\b", t):
        mult = 100_000
    elif re.search(r"\bcrores?\b", t):
        mult = 10_000_000
    t = re.sub(r"(₹|rs\.?|inr|/-|\(|\)|lakhs?|lacs?|crores?)", "", t)
    t = t.replace(",", "").replace(" ", "")
    neg = t.startswith("-")
    m = re.search(r"\d+(\.\d+)?", t)
    if not m:
        return None
    try:
        v = Decimal(m.group(0)) * mult
    except InvalidOperation:
        return None
    return -v if neg else v


def _words_to_int(words: list[str]) -> int | None:
    total, current, seen = 0, 0, False
    for w in words:
        if w in _UNITS:
            current += _UNITS[w]
            seen = True
        elif w == "hundred":
            current = max(current, 1) * 100
            seen = True
        elif w in _SCALES:
            total += max(current, 1) * _SCALES[w]
            current = 0
            seen = True
        else:
            return None
    return total + current if seen else None


def parse_words(s: str | None) -> Decimal | None:
    """Parse amount in words. Returns rupees as Decimal (paise as decimals) or None."""
    if not s:
        return None
    t = re.sub(r"[^a-z ]", " ", s.lower().replace("-", " "))
    t = re.sub(r"\s+", " ", t)
    paise = 0
    pm = re.search(r"\b(paise|paisa)\b", t)
    if pm:
        head = t[:pm.start()]
        if " and " in head:  # "... rupees X and Y paise"
            rup_part, paise_part = head.rsplit(" and ", 1)
        else:  # no 'and': paise = trailing tens(+unit) group
            toks = head.split()
            k = len(toks)
            if k and toks[-1] in _UNITS and _UNITS[toks[-1]] < 10 and k > 1 and toks[-2] in _UNITS and _UNITS[toks[-2]] >= 20:
                k -= 2
            elif k and toks[-1] in _UNITS:
                k -= 1
            rup_part, paise_part = " ".join(toks[:k]), " ".join(toks[k:])
        p = _words_to_int(paise_part.split())
        if p is None or p >= 100:
            return None
        paise, t = p, rup_part
    t = re.sub(r"\b(indian|rupees?|rs|inr|only|and|amount|in|words|total|chargeable|the|of)\b", " ", t)
    main = t.split()
    rupees = _words_to_int(main)
    if rupees is None:
        return None
    return Decimal(rupees) + Decimal(paise) / 100


_ONES = ["", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten", "Eleven",
         "Twelve", "Thirteen", "Fourteen", "Fifteen", "Sixteen", "Seventeen", "Eighteen", "Nineteen"]
_TENS = ["", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety"]


def _two(n: int) -> str:
    return _ONES[n] if n < 20 else (_TENS[n // 10] + (" " + _ONES[n % 10] if n % 10 else ""))


def _three(n: int) -> str:
    h, r = divmod(n, 100)
    out = (_ONES[h] + " Hundred") if h else ""
    if r:
        out += (" " if out else "") + _two(r)
    return out


def int_to_indian_words(n: int) -> str:
    if n == 0:
        return "Zero"
    parts = []
    for div, name in ((10_000_000, "Crore"), (100_000, "Lakh"), (1_000, "Thousand")):
        q, n = divmod(n, div)
        if q:
            parts.append((_three(q) if q >= 100 else _two(q)) + " " + name)
    if n:
        parts.append(_three(n))
    return " ".join(parts)


def amount_to_words(x) -> str:
    total_paise = int(q2(x) * 100)
    rupees, paise = divmod(total_paise, 100)
    s = "Rupees " + int_to_indian_words(rupees)
    if paise:
        s += " and " + _two(paise) + " Paise"
    return s + " Only"


def format_inr(x, decimals: int = 2) -> str:
    """Indian digit grouping: 1,23,45,678.00"""
    x = q2(x)
    neg = x < 0
    s = f"{abs(x):.{decimals}f}"
    whole, _, frac = s.partition(".")
    if len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        head = re.sub(r"(\d)(?=(\d\d)+$)", r"\1,", head)
        whole = head + "," + tail
    out = whole + ("." + frac if decimals else "")
    return ("-" if neg else "") + out
