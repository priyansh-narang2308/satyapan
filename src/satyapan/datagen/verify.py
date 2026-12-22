"""Check generated splits without showing any document: hashes, quotas, ground truth, duplicates and overlap.
Prints counts and failing document ids only, so the certification and test splits stay unseen.

usage: python -m satyapan.datagen.verify            all splits that have a manifest
"""
from __future__ import annotations

import hashlib
import json
import sys
from collections import Counter
from decimal import Decimal
from pathlib import Path

import cv2

from satyapan.datagen.build import SPLITS, stratified
from satyapan.datagen.degrade import DEGRADATIONS
from satyapan.datagen.invoice import SCORED_FIELDS
from satyapan.validate.amounts import parse_words
from satyapan.validate.gst import gstin_check_char

ROOT = Path(__file__).resolve().parents[3]
IDENTITY = ("supplier_gstin", "buyer_gstin")


def gstin_ok(g: str) -> bool:
    return len(g) == 15 and gstin_check_char(g[:14]) == g[14]


def truth_errors(r: dict) -> list[str]:
    """Recompute what the page should say from its line items and scenario, independently of the generator's totals."""
    e, sc, t, x, p = [], r["scenario"], r["truth"], r["expected"], r["printed"]
    if sc == "blank_page":
        ok = all(v is None for v in t.values()) and set(x.values()) == {"ABSTAIN"}
        return [] if ok else ["blank page has values"]
    D = Decimal
    taxable = sum((D(i["rate"]) * i["qty"] for i in r["items"]), D(0))
    raw_tax = sum((D(i["rate"]) * i["qty"] * D(i["gst_rate"]) / 100 for i in r["items"]), D(0))
    if D(t["taxable_value"]) != taxable:
        e.append("taxable value")
    if D(t["total_tax"]) != D(p["cgst"]) + D(p["sgst"]) + D(p["igst"]):
        e.append("tax heads do not add up")
    if abs(D(t["total_tax"]) - raw_tax) > D("0.01") * len(r["items"]):
        e.append("tax does not follow the rates")
    if (D(p["igst"]) == 0) != (r["supplier_state"] == r["buyer_state"]):
        e.append("wrong kind of tax for the states")
    right = abs(D(t["total_amount"]) - taxable - D(t["total_tax"])) <= D("0.5")
    if right == (sc == "arithmetic_error"):
        e.append("printed total")
    if (parse_words(p["amount_in_words"]) == D(t["total_amount"])) == (sc in ("words_mismatch", "arithmetic_error")):
        e.append("amount in words")
    if gstin_ok(t["supplier_gstin"]) == (sc == "invalid_gstin_printed"):
        e.append("supplier GSTIN checksum")
    if t["buyer_gstin"] and not gstin_ok(t["buyer_gstin"]):
        e.append("buyer GSTIN checksum")
    want = {f: "ACCEPT" for f in SCORED_FIELDS}
    want.update({f: "ABSTAIN" for f in r["hidden_fields"]})
    want.update({f: "REVIEW_OR_ABSTAIN" for f in r["occluded_fields"]})
    if sc in ("words_mismatch", "arithmetic_error"):
        want["total_amount"] = "REVIEW"
    if sc == "invalid_gstin_printed":
        want["supplier_gstin"] = "REVIEW"
    if sc == "wrong_doc":
        want = {f: "REVIEW_OR_ABSTAIN" for f in SCORED_FIELDS}
    if x != want:
        e.append("expected status")
    if any((t[f] is None) != (f in r["hidden_fields"]) for f in SCORED_FIELDS):
        e.append("missing value")
    return e


def quota_errors(split: str, recs: list[dict]) -> list[str]:
    import random
    n, seed, tpls, mix, p = SPLITS[split]
    e = [] if len(recs) == n else [f"{len(recs)} documents, expected {n}"]
    deg = round(n * p)
    want = {"scenario": Counter(stratified(random.Random(0), n, mix)),
            "template": Counter(tpls[k % len(tpls)] for k in range(n)),
            "degradation": Counter(stratified(random.Random(0), deg, {k: 1 for k in DEGRADATIONS[1:]}) + ["none"] * (n - deg))}
    got = {"scenario": Counter(r["scenario"] for r in recs), "template": Counter(r["template"] for r in recs),
           "degradation": Counter(r["degradation"]["kind"] for r in recs)}
    e += [f"{k} quotas" for k in want if +want[k] != got[k]]
    if {r["seed"] for r in recs} != {seed}:
        e.append("seed")
    return e


def verify(root: Path = ROOT, splits=None) -> dict:
    splits = splits or [s for s in SPLITS if (root / f"data/manifests/{s}.jsonl").exists()]
    out, seen_id, seen_img = {}, {}, {}
    for s in splits:
        recs = [json.loads(line) for line in (root / f"data/manifests/{s}.jsonl").read_text().splitlines()]
        bad = [f"{s}: {m}" for m in quota_errors(s, recs)]
        for r in recs:
            b = (root / r["image"]).read_bytes()
            h = hashlib.sha256(b).hexdigest()
            errs = truth_errors(r)
            if h != r["sha256"]:
                errs.append("image hash")
            im = cv2.imread(str(root / r["image"]), cv2.IMREAD_GRAYSCALE)
            if im is None or (r["scenario"] != "blank_page" and im.std() < 5):
                errs.append("image is unreadable or empty")
            if h in seen_img and r["scenario"] != "blank_page":
                errs.append(f"same image as {seen_img[h]}")
            seen_img[h] = r["doc_id"]
            for f in IDENTITY:
                if r[f] in seen_id and seen_id[r[f]] != r["doc_id"]:
                    errs.append(f"{f} also on {seen_id[r[f]]}")
                seen_id[r[f]] = r["doc_id"]
            bad += [f"{r['doc_id']}: {m}" for m in errs]
        out[s] = {"documents": len(recs), "scenarios": dict(sorted(Counter(r["scenario"] for r in recs).items())),
                  "templates": dict(sorted(Counter(r["template"] for r in recs).items())),
                  "degraded": sum(r["degradation"]["kind"] != "none" for r in recs), "problems": bad}
    return out


if __name__ == "__main__":
    rep = verify()
    for k, v in rep.items():
        print(k, json.dumps(v))
    sys.exit(any(v["problems"] for v in rep.values()))
