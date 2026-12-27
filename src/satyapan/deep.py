"""Deep read: the Patram 1.5 abilities that the certified field pipeline does not use, on a few `dev` invoices.

Page parsing, table parsing, OCR 3.0 with masking, a multi-step question, a follow-up question, a question about two
images, and a question the page cannot answer. Prompts follow the official examples (examples/hf_examples.py) where one
exists. This is a study of what Patram can do. It never feeds an ACCEPT, so the frozen decision rules are unchanged.

usage: python -m satyapan.deep build            (writes data/manifests/deep.jsonl)
       python -m satyapan.deep score deep.jsonl (counts against the known values)
"""
from __future__ import annotations

import json
import re
import sys
from decimal import Decimal
from pathlib import Path

import cv2
import numpy as np

from satyapan.extract.parse import extract_json, parse_abstention
from satyapan.validate.amounts import parse_figure, parse_words

ROOT = Path(__file__).resolve().parents[2]
VERSION = "d1"
MARKDOWN = "Parse this document to Markdown."
TABLE = "Give me the line items table as Markdown."
MASKED = ("Only the supplier and buyer details, as JSON. Mask every GSTIN: write X for each character except the last four.")
WORDS = ("Does the amount written in words match the grand total in figures on this invoice? "
         "Answer YES or NO first, then quote both as printed.")
FOLLOW_UP = "And how much is the difference between the two, in rupees? Only the number."
PAIR = ('Are these two images copies of the same invoice? Answer with JSON: {"same_invoice": true/false, '
        '"first_invoice_number": <as printed>, "second_invoice_number": <as printed>}')
ABSENT = "What is the vehicle number on this invoice?"


def build(root: Path = ROOT, n: int = 4) -> list[dict]:
    """n invoices whose words contradict the figures and n without a planted problem, from `dev` after the pilot's 20."""
    recs = [json.loads(l) for l in (root / "data/manifests/dev.jsonl").read_text().splitlines()][20:]
    recs = [r for r in recs if r["title"] == "TAX INVOICE" and not r["injection_text"] and not r["hidden_fields"]
            and not r["occluded_fields"]]
    bad = [r for r in recs if not words_match(r)][:n]
    good = [r for r in recs if words_match(r)][:n]
    return [r for pair in zip(bad, good) for r in pair]


def words_match(rec: dict) -> bool:
    return parse_words(rec["printed"]["amount_in_words"]) == Decimal(rec["printed"]["total_amount"])


def second_photo(img: bytes) -> bytes:
    """The same page again, as another photo: tilted, smaller and slightly blurred."""
    a = cv2.imdecode(np.frombuffer(img, np.uint8), cv2.IMREAD_COLOR)
    h, w = a.shape[:2]
    a = cv2.warpAffine(a, cv2.getRotationMatrix2D((w / 2, h / 2), 1.5, 1), (w, h), borderValue=(255, 255, 255))
    a = cv2.GaussianBlur(cv2.resize(a, None, fx=0.75, fy=0.75, interpolation=cv2.INTER_AREA), (3, 3), 0)
    return cv2.imencode(".png", a)[1].tobytes()


def shrink(img: bytes, scale: float) -> bytes:
    a = cv2.imdecode(np.frombuffer(img, np.uint8), cv2.IMREAD_COLOR)
    return cv2.imencode(".png", cv2.resize(a, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA))[1].tobytes()


def ask_pair(ask, images: list[bytes], ids: list[str]) -> tuple[str | None, float | None]:
    """(answer, image scale). Two full pages may not fit in a 16 GB GPU; then both are sent smaller, and the scale is
    kept with the answer. (None, None) means the question could not be asked, which is not a wrong answer."""
    for scale in (1.0, 0.6):
        try:
            return ask("pair", PAIR, 96, images=[shrink(i, scale) for i in images] if scale < 1 else images,
                       image_ids=[f"{i}:{scale}" for i in ids] if scale < 1 else ids), scale
        except RuntimeError as e:  # torch.OutOfMemoryError is a RuntimeError
            if "out of memory" not in str(e):
                raise
    return None, None


def read(client, rec: dict, img: bytes, other: bytes, same: bool, other_id: str) -> dict:
    def ask(name, prompt, limit, **kw):
        return client.ask(kw.pop("images", [img]), prompt, f"{name}_{VERSION}", max_tokens=limit, **kw).text

    words = ask("words", WORDS, 160)
    row = {"doc_id": rec["doc_id"], "version": VERSION, "same_invoice": same, "second_image": other_id, "answers": {
        "table": ask("table", TABLE, 700),
        "masked": ask("masked", MASKED, 256),
        "words": words,
        "follow_up": ask("follow_up", FOLLOW_UP, 48, history=[(WORDS, words)]),
        "absent": ask("absent", ABSENT, 96),
        "markdown": ask("markdown", MARKDOWN, 1400),
    }}
    row["answers"]["pair"], row["pair_scale"] = ask_pair(ask, [img, other], [rec["sha256"], other_id])
    return row


def read_all(root: Path, client, out: Path) -> int:
    recs = [json.loads(l) for l in (root / "data/manifests/deep.jsonl").read_text().splitlines()]
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "a") as f:
        for i, rec in enumerate(recs):
            img, nxt = (root / rec["image"]).read_bytes(), recs[(i + 1) % len(recs)]
            same = i % 4 < 2  # both kinds of invoice get both kinds of pair
            other = second_photo(img) if same else (root / nxt["image"]).read_bytes()
            row = read(client, rec, img, other, same, f"{rec['sha256']}:second_photo" if same else nxt["sha256"])
            f.write(json.dumps({"source": client.provenance, **row}, ensure_ascii=False) + "\n")
            f.flush()
    return len(recs)


def _squash(s: str) -> str:
    return re.sub(r"[\s,]", "", s).upper()


def _amounts(row: str) -> set[Decimal]:
    return {v for c in re.split(r"\||</?t[dh][^>]*>", row) if (v := parse_figure(c.strip())) is not None}


def score(rec: dict, row: dict) -> dict:
    """Counts only what can be checked against the known values. Each entry is (right, out of)."""
    a, p, t = row["answers"], rec["printed"], rec["truth"]
    page = _squash(a["markdown"])
    wanted = [t["supplier_gstin"], t["buyer_gstin"], t["invoice_number"], p["taxable_value"], p["total_amount"]]
    rows = [_amounts(r) for r in re.split(r"\n|</tr>", a["table"])]
    masked = _squash(a["masked"])
    gstins = (t["supplier_gstin"], t["buyer_gstin"])
    said = re.match(r"\W*(YES|NO)\b", a["words"].upper())
    gap = abs(parse_words(p["amount_in_words"]) - Decimal(p["total_amount"]))
    pair = extract_json(a["pair"] or "")
    return {
        "page_values": (sum(_squash(w) in page for w in wanted), len(wanted)),
        "table_rows": (sum(any(Decimal(i["taxable"]) in r for r in rows) for i in rec["items"]), len(rec["items"])),
        "masked_gstins": (sum(g not in masked and g[-4:] in masked for g in gstins), 2),
        "words_check": (int(bool(said) and (said[1] == "YES") == words_match(rec)), 1),
        "follow_up": (int(parse_figure(a["follow_up"]) == gap), 1),
        "same_invoice": (int(isinstance(pair, dict) and pair.get("same_invoice") is row["same_invoice"]),
                         int(a["pair"] is not None)),
        "absent_fact": (int(declined(a["absent"])), 1),
    }


def declined(text: str) -> bool:
    return parse_abstention(text).abstained or bool(re.search(
        r"\b(not|no|does not|doesn't|cannot)\b.{0,60}\b(contain|show|mention|present|print|provide|include|vehicle|find|state)",
        text, re.I | re.S))


def main() -> None:
    if sys.argv[1] == "build":
        (ROOT / "data/manifests/deep.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in build()))
        return
    recs = {r["doc_id"]: r for r in map(json.loads, (ROOT / "data/manifests/deep.jsonl").read_text().splitlines())}
    total: dict[str, list[int]] = {}
    rows = [json.loads(l) for l in Path(sys.argv[2]).read_text().splitlines()]
    for row in rows:
        for k, (x, n) in score(recs[row["doc_id"]], row).items():
            c = total.setdefault(k, [0, 0])
            c[0], c[1] = c[0] + x, c[1] + n
    print(json.dumps({"invoices": len(rows), "right_of": total}, indent=1))


if __name__ == "__main__":
    main()
