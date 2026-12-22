"""Deterministic GST consistency checks. Pure functions, no model calls.

Scope and limits (read before relying on these):
- These are STRUCTURAL / CONSISTENCY checks on what is printed. They never establish that a GSTIN is
  registered, active, or belongs to the named party (that needs the GST portal; `registry_verified` is always None).
- They do not decide input-tax-credit eligibility (which also depends on GSTR-2B matching, receipt of goods,
  payment within 180 days, blocked credits under s.17(5), etc.).

GSTIN check character: Luhn mod 36 over the 36-character alphabet. Cross-checked against python-stdnum's
implementation (tests/test_validators.py::test_checksum_matches_stdnum) and the published worked example
06AAGCH6000C1Z9.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, asdict
from datetime import date
from decimal import Decimal

CHARSET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"

# GST state/UT codes. `legacy` codes still appear on older or migrated registrations.
STATE_CODES = {
    "01": "Jammu and Kashmir", "02": "Himachal Pradesh", "03": "Punjab", "04": "Chandigarh",
    "05": "Uttarakhand", "06": "Haryana", "07": "Delhi", "08": "Rajasthan", "09": "Uttar Pradesh",
    "10": "Bihar", "11": "Sikkim", "12": "Arunachal Pradesh", "13": "Nagaland", "14": "Manipur",
    "15": "Mizoram", "16": "Tripura", "17": "Meghalaya", "18": "Assam", "19": "West Bengal",
    "20": "Jharkhand", "21": "Odisha", "22": "Chhattisgarh", "23": "Madhya Pradesh", "24": "Gujarat",
    "25": "Daman and Diu", "26": "Dadra and Nagar Haveli and Daman and Diu", "27": "Maharashtra",
    "28": "Andhra Pradesh (old)", "29": "Karnataka", "30": "Goa", "31": "Lakshadweep", "32": "Kerala",
    "33": "Tamil Nadu", "34": "Puducherry", "35": "Andaman and Nicobar Islands", "36": "Telangana",
    "37": "Andhra Pradesh", "38": "Ladakh", "97": "Other Territory", "99": "Centre Jurisdiction",
}
LEGACY_STATE_CODES = {"25", "28"}
# The generator only uses current codes for invoices it creates.
CURRENT_STATE_CODES = {k: v for k, v in STATE_CODES.items() if k not in LEGACY_STATE_CODES | {"97", "99"}}

# Rates commonly printed on invoices (GST 2.0 slabs from 22 Sep 2025: 0/5/18/40; older 12/28; special 0.1/0.25/1.5/3).
# A PLAUSIBILITY signal only. Never a legal validation, and never a hard gate.
COMMON_RATES = {Decimal(x) for x in ("0", "0.1", "0.25", "1.5", "3", "5", "12", "18", "28", "40")}

PAN_RE = re.compile(r"^[A-Z]{3}[ABCFGHLJPT][A-Z][0-9]{4}[A-Z]$")
TAN_RE = re.compile(r"^[A-Z]{4}[0-9]{5}[A-Z]$")


def gstin_check_char(first14: str) -> str:
    total = 0
    for i, ch in enumerate(first14):
        v = CHARSET.index(ch) * (2 if i % 2 else 1)
        total += v // 36 + v % 36
    return CHARSET[(36 - total % 36) % 36]


def normalise_gstin(s: str | None) -> str | None:
    if s is None:
        return None
    s = re.sub(r"[\s\-\.:/]", "", str(s)).upper()
    return s or None


@dataclass
class GstinCheck:
    normalised: str | None
    length_ok: bool = False
    charset_ok: bool = False
    checksum_ok: bool = False
    kind: str = "unknown"            # regular | tds | tcs | non_standard | unknown
    state_code: str | None = None
    state_known: bool = False
    state_legacy: bool = False
    pan_shape_ok: bool | None = None  # only meaningful for regular registrations
    structurally_valid: bool = False  # every applicable structural rule holds
    registry_verified: None = None    # never established here

    def as_dict(self) -> dict:
        return asdict(self)


def check_gstin(s: str | None) -> GstinCheck:
    g = normalise_gstin(s)
    r = GstinCheck(normalised=g)
    if not g:
        return r
    r.length_ok = len(g) == 15
    r.charset_ok = all(c in CHARSET for c in g)
    if not (r.length_ok and r.charset_ok):
        return r
    r.checksum_ok = gstin_check_char(g[:14]) == g[14]
    r.state_code = g[:2]
    r.state_known = g[:2] in STATE_CODES
    r.state_legacy = g[:2] in LEGACY_STATE_CODES
    if g[13] == "Z":
        r.kind = "regular"
        r.pan_shape_ok = bool(PAN_RE.match(g[2:12])) and g[12] != "0"
        r.structurally_valid = r.checksum_ok and r.state_known and r.pan_shape_ok
    elif g[13] == "D":
        r.kind = "tds"
    elif g[13] == "C":
        r.kind = "tcs"
    else:
        r.kind = "non_standard"   # e.g. UIN / NRTP / OIDAR formats: structure rules not encoded here
    if r.kind in {"tds", "tcs", "non_standard"}:
        # Only the checksum and state code are checked; the middle block may be TAN- or otherwise shaped.
        r.structurally_valid = r.checksum_ok and r.state_known
    return r


def gstin_ok(s: str | None) -> bool:
    """Regular GSTIN that passes every structural rule (the common case on B2B invoices)."""
    c = check_gstin(s)
    return c.kind == "regular" and c.structurally_valid


def make_gstin(state: str, pan: str, entity: str = "1") -> str:
    first14 = f"{state}{pan}{entity}Z"
    return first14 + gstin_check_char(first14)


def state_from_text(text: str | None) -> str | None:
    """Map 'Maharashtra (27)', '27-Maharashtra', 'maharashtra', '27' → '27'."""
    if not text:
        return None
    t = str(text).strip()
    m = re.search(r"(?<!\d)(\d{2})(?!\d)", t)
    if m and m.group(1) in STATE_CODES:
        return m.group(1)
    t = re.sub(r"\(\s*[A-Za-z]{2}\s*\)", " ", t)  # "Tamil Nadu (TN)": the letter code is redundant
    tl = re.sub(r"\s+", " ", re.sub(r"[^a-z ]", " ", t.lower())).strip()
    if not tl:
        return None
    for code, name in CURRENT_STATE_CODES.items():
        if name.lower() == tl:
            return code
    for code, name in CURRENT_STATE_CODES.items():
        if len(tl) > 4 and name.lower().startswith(tl):
            return code
    return None


def rate_is_common(rate) -> bool:
    try:
        return Decimal(str(rate)).normalize() in {r.normalize() for r in COMMON_RATES}
    except Exception:
        return False


def tax_regime_consistent(supplier_gstin: str | None, place_of_supply_code: str | None,
                          cgst: Decimal | None, sgst: Decimal | None, igst: Decimal | None) -> bool | None:
    """Heuristic consistency: intra-state → CGST = SGST and no IGST; inter-state → IGST only.
    Returns None when not checkable. Known exceptions (SEZ supplies, exports, some deemed inter-state supplies)
    make a False a reason for REVIEW, never proof of an error."""
    g = normalise_gstin(supplier_gstin)
    if not g or not place_of_supply_code or None in (cgst, sgst, igst):
        return None
    intra = g[:2] == place_of_supply_code
    if intra:
        return igst == 0 and abs(cgst - sgst) <= Decimal("0.01") and cgst > 0
    return cgst == 0 and sgst == 0 and igst > 0


def parse_date(s: str | None) -> date | None:
    if not s:
        return None
    s = str(s).strip()
    months = {m: i + 1 for i, m in enumerate(
        ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}
    try:
        m = re.match(r"^(\d{4})-(\d{2})-(\d{2})$", s)
        if m:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        m = re.match(r"^(\d{1,2})[\-/\. ](\d{1,2})[\-/\. ](\d{2,4})$", s)
        if m:
            d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
            return date(y + 2000 if y < 100 else y, mo, d)
        m = re.match(r"^(\d{1,2})[\-/ ]?([A-Za-z]{3})[A-Za-z]*[\-/,\. ]+(\d{2,4})$", s)
        if m:
            d, mo, y = int(m.group(1)), months[m.group(2).lower()], int(m.group(3))
            return date(y + 2000 if y < 100 else y, mo, d)
        m = re.match(r"^([A-Za-z]{3})[A-Za-z]*\.? (\d{1,2}),? (\d{4})$", s)
        if m:
            return date(int(m.group(3)), months[m.group(1).lower()], int(m.group(2)))
    except (ValueError, KeyError):
        return None
    return None
