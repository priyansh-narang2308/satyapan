"""Tolerant parsing of Patram outputs: JSON repair and abstention parsing."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass

ABSTAIN_RE = re.compile(r"i\s*don[’'`]?t\s*know\s*[:\-–,.]?\s*(?P<rest>.*)", re.I | re.S)
GUESS_RE = re.compile(r"best\s*guess\s*[:\-–]?\s*(?P<guess>[^.;\n]+(?:\.\d+)?)", re.I)
REASON_CATS = {
    "blurred": r"blur|smudg|faint|unclear|illegib|unread|low.?res|pixel",
    "occluded": r"cover|obscur|hidden|stain|blot|block|cut off|cropped|torn",
    "missing": r"not (?:on|in|present|shown|given|found|visible|mentioned)|no .* (?:on|in) the|missing|absent|doesn",
    "conflict": r"conflict|contradict|mismatch|differ|inconsistent|two different|does not match",
    "ambiguous": r"ambigu|which one|multiple|more than one",
}


@dataclass
class Read:
    value: str | None          # the asserted value (None if abstained without a guess or absent)
    abstained: bool
    reason: str | None         # category
    reason_text: str | None
    best_guess: str | None
    raw: str


def parse_abstention(text: str | None) -> Read:
    raw = "" if text is None else str(text)
    t = raw.strip().strip('"').strip()
    if t.lower() in {"", "null", "none", "n/a", "na", "not available", "not mentioned"}:
        return Read(None, False, "missing" if t else None, None, None, raw)
    m = ABSTAIN_RE.search(t)
    if not m:
        return Read(t, False, None, None, None, raw)
    rest = m.group("rest").strip()
    g = GUESS_RE.search(rest)
    guess = g.group("guess").strip().rstrip(",") if g else None
    reason = rest[: g.start()].strip() if g else rest
    cat = next((c for c, pat in REASON_CATS.items() if re.search(pat, reason, re.I)), "other")
    return Read(None, True, cat, reason or None, guess, raw)


def extract_json(text: str) -> dict | list | None:
    """Find and parse the first JSON object/array in text, repairing common issues."""
    if not text:
        return None
    t = re.sub(r"```(?:json)?", "", text).strip()
    start = min([i for i in (t.find("{"), t.find("[")) if i >= 0], default=-1)
    if start < 0:
        return None
    opener = t[start]
    closer = "}" if opener == "{" else "]"
    depth, end, in_str, esc = 0, -1, False, False
    for i in range(start, len(t)):
        ch = t[i]
        if in_str:
            esc = (ch == "\\" and not esc)
            if ch == '"' and not esc:
                in_str = False
            elif ch != "\\":
                esc = False
            continue
        if ch == '"':
            in_str = True
        elif ch in "{[":
            depth += 1
        elif ch in "}]":
            depth -= 1
            if depth == 0:
                end = i
                break
    cand = t[start:end + 1] if end > 0 else t[start:] + closer * max(depth, 1)
    for attempt in (cand, re.sub(r",\s*([}\]])", r"\1", cand), cand.replace("'", '"')):
        try:
            return json.loads(attempt)
        except json.JSONDecodeError:
            continue
    return None
