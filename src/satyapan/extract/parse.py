"""Tolerant parsing of Patram outputs: JSON repair and abstention parsing."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass

ABSTAIN_RE = re.compile(r"i\s*don[’'`]?t\s*know\s*[:\-–,.]?\s*(?P<rest>.*)", re.I | re.S)
GUESS_RE = re.compile(r"best\s*guess\s*[:\-–]?\s*(?P<guess>[^.;\n]+(?:\.\d+)?)", re.I)
# Patram 1.5 marks unreadable text with tags (observed on the Playground, 21 Dec 2026):
#   <heavy_blur></heavy_blur>              no reading offered
#   <heavy_blur>445/25-26?</heavy_blur>    a flagged guess
#   <partial_blur>23AEWCE62922X</partial_blur>   a flagged guess
# Any markup inside a field value means it is not a clean read, so an unknown tag also abstains.
TAG_RE = re.compile(r"</?\s*([A-Za-z][\w-]*)\s*/?>")
# Free-text refusals, as seen in Chat answers. Only applied to sentences, never to short values.
REFUSAL_RE = re.compile(r"(?:can[’']?t|cannot|can not|unable to)\s+(?:read|find|make out|see|locate)"
                        r"|(?:isn[’']?t|is not|not)\s+(?:legible|readable|visible|shown|printed|present|on (?:this|the))", re.I)
REASON_CATS = {
    "blurred": r"blur|smudg|faint|clear|legib|unread|low.?res|pixel",
    "occluded": r"cover|obscur|hidden|stain|blot|block(?:ed|ing)|cut off|cropped|torn",
    "missing": r"not (?:on|in|present|shown|given|found|visible|mentioned|printed)|(?:does|do)(?: not|n[’']?t) (?:\w+ )?(?:show|contain|include|display|print|have|list|mention|give|state)|no .* (?:on|in) the|missing|absent|doesn|isn[’']?t (?:shown|printed|present|on)|(?:can[’']?t|cannot) find|blank",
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
    if t.startswith("{"):  # e.g. {"answer": "..."}: unwrap a single scalar
        j = extract_json(t)
        if isinstance(j, dict) and len(j) == 1 and not isinstance(v := next(iter(j.values())), (dict, list)):
            inner = parse_abstention(None if v is None else str(v))
            inner.raw = raw
            return inner
    tags = [x.lower() for x in TAG_RE.findall(t)]
    if tags:
        guess = TAG_RE.sub("", t).strip().rstrip("?").strip()
        return Read(None, True, "blurred" if any("blur" in x for x in tags) else "other", tags[0], guess or None, raw)
    m = ABSTAIN_RE.search(t)
    if not m and len(t.split()) >= 5 and REFUSAL_RE.search(t):
        cat = next((c for c, pat in REASON_CATS.items() if re.search(pat, t, re.I)), "other")
        return Read(None, True, cat, t, None, raw)
    if not m:
        return Read(t, False, None, None, None, raw)
    rest = m.group("rest").strip()
    g = GUESS_RE.search(rest)
    guess = g.group("guess").strip().rstrip(",") if g else None
    reason = rest[: g.start()].strip() if g else rest
    cat = next((c for c, pat in REASON_CATS.items() if re.search(pat, reason, re.I)), "other")
    return Read(None, True, cat, reason or None, guess, raw)


def extract_json(text: str, numbers_as_text: bool = False) -> dict | list | None:
    """Find and parse the first JSON object/array in text, repairing common issues.
    numbers_as_text keeps 28.000 as "28.000" (on a receipt that is 28000, not 28)."""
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
            return json.loads(attempt, **({"parse_float": str, "parse_int": str} if numbers_as_text else {}))
        except json.JSONDecodeError:
            continue
    return None
