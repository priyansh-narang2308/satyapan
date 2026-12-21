"""Deterministic GST validators. Pure functions, no model calls.

References: GSTIN structure (CBIC): 2-digit state code + 10-char PAN + entity code + 'Z' (default) + check char.
Check character: mod-36 algorithm over base-36 values with alternating factors 1, 2.
"""
from __future__ import annotations

import re
from datetime import date

CHARSET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"

# GST state / UT codes (CBIC). 97 = Other Territory, 99 = Centre Jurisdiction.
STATE_CODES = {
    "01": "Jammu and Kashmir", "02": "Himachal Pradesh", "03": "Punjab", "04": "Chandigarh",
    "05": "Uttarakhand", "06": "Haryana", "07": "Delhi", "08": "Rajasthan", "09": "Uttar Pradesh",
    "10": "Bihar", "11": "Sikkim", "12": "Arunachal Pradesh", "13": "Nagaland", "14": "Manipur",
    "15": "Mizoram", "16": "Tripura", "17": "Meghalaya", "18": "Assam", "19": "West Bengal",
    "20": "Jharkhand", "21": "Odisha", "22": "Chhattisgarh", "23": "Madhya Pradesh", "24": "Gujarat",
    "26": "Dadra and Nagar Haveli and Daman and Diu", "27": "Maharashtra", "29": "Karnataka",
    "30": "Goa", "31": "Lakshadweep", "32": "Kerala", "33": "Tamil Nadu", "34": "Puducherry",
    "35": "Andaman and Nicobar Islands", "36": "Telangana", "37": "Andhra Pradesh", "38": "Ladakh",
    "97": "Other Territory", "99": "Centre Jurisdiction",
}

# Rates seen on invoices: GST 2.0 slabs (from 22 Sep 2025: 0/5/18/40) plus legacy 12/28 and special 0.25/3/1.5.
VALID_RATES = {0.0, 0.1, 0.25, 1.5, 3.0, 5.0, 12.0, 18.0, 28.0, 40.0}

GSTIN_RE = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")
PAN_RE = re.compile(r"^[A-Z]{3}[ABCFGHLJPT][A-Z][0-9]{4}[A-Z]$")


def gstin_check_char(first14: str) -> str:
    total = 0
    for i, ch in enumerate(first14):
        v = CHARSET.index(ch) * (2 if i % 2 else 1)
        total += v // 36 + v % 36
    return CHARSET[(36 - total % 36) % 36]


def normalise_gstin(s: str | None) -> str | None:
    if s is None:
        return None
    s = re.sub(r"[\s\-\.:]", "", str(s)).upper()
    return s or None


def validate_gstin(s: str | None) -> dict:
    """Returns {'format': bool, 'checksum': bool, 'state_known': bool, 'pan_format': bool}."""
    g = normalise_gstin(s)
    out = {"format": False, "checksum": False, "state_known": False, "pan_format": False}
    if not g or len(g) != 15 or any(c not in CHARSET for c in g):
        return out
    out["format"] = bool(GSTIN_RE.match(g))
    out["checksum"] = gstin_check_char(g[:14]) == g[14]
    out["state_known"] = g[:2] in STATE_CODES
    out["pan_format"] = bool(PAN_RE.match(g[2:12]))
    return out


def gstin_ok(s: str | None) -> bool:
    return all(validate_gstin(s).values())


def make_gstin(state: str, pan: str, entity: str = "1") -> str:
    first14 = f"{state}{pan}{entity}Z"
    return first14 + gstin_check_char(first14)


def state_from_text(text: str | None) -> str | None:
    """Map 'Maharashtra (27)', '27-Maharashtra', 'maharashtra' → '27'."""
    if not text:
        return None
    t = str(text).strip()
    m = re.search(r"\b(\d{2})\b", t)
    if m and m.group(1) in STATE_CODES:
        return m.group(1)
    tl = re.sub(r"[^a-z ]", " ", t.lower())
    tl = re.sub(r"\s+", " ", tl).strip()
    for code, name in STATE_CODES.items():
        if name.lower() == tl or (len(tl) > 4 and name.lower().startswith(tl)):
            return code
    return None


def rate_valid(rate: float | None) -> bool:
    return rate is not None and round(float(rate), 2) in VALID_RATES


def close(a: float | None, b: float | None, tol: float = 1.0) -> bool:
    """Equality within `tol` rupees (invoices round to the rupee)."""
    return a is not None and b is not None and abs(float(a) - float(b)) <= tol


def tax_regime_ok(supplier_gstin: str | None, place_of_supply_code: str | None,
                  cgst: float | None, sgst: float | None, igst: float | None) -> bool | None:
    """Intra-state supply → CGST+SGST (equal), inter-state → IGST. None if not checkable."""
    g = normalise_gstin(supplier_gstin)
    if not g or not place_of_supply_code:
        return None
    intra = g[:2] == place_of_supply_code
    c, s, i = (cgst or 0.0), (sgst or 0.0), (igst or 0.0)
    if intra:
        return i == 0 and close(c, s, 0.5)
    return c == 0 and s == 0


def parse_date(s: str | None) -> date | None:
    if not s:
        return None
    s = str(s).strip()
    months = {m: i + 1 for i, m in enumerate(
        ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}
    m = re.match(r"^(\d{1,2})[\-/\. ](\d{1,2})[\-/\. ](\d{2,4})$", s)
    try:
        if m:
            d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
            y = y + 2000 if y < 100 else y
            return date(y, mo, d)
        m = re.match(r"^(\d{1,2})[\-/ ]?([A-Za-z]{3})[A-Za-z]*[\-/, ]+(\d{2,4})$", s)
        if m:
            d, mo, y = int(m.group(1)), months[m.group(2).lower()], int(m.group(3))
            y = y + 2000 if y < 100 else y
            return date(y, mo, d)
        m = re.match(r"^(\d{4})-(\d{2})-(\d{2})$", s)
        if m:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except (ValueError, KeyError):
        return None
    return None
