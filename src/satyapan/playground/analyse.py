"""Score the logged Playground reads against generator truth, and replay them through the decision gates.

These are small, purposely chosen `dev` samples (many were picked because they are hard). Counts are reported as
k/n. They are NOT benchmark metrics and never feed calibration, certification or any headline claim.

usage: python -m satyapan.playground.analyse      (writes results/playground/analysis.json, prints a summary)
"""
from __future__ import annotations

import json
import re
from collections import Counter
from decimal import Decimal
from pathlib import Path

from satyapan.datagen.invoice import SCORED_FIELDS
from satyapan.decide.checks import run_checks
from satyapan.decide.evidence import DocumentEvidence, Observation, normalise, summarise_agreement
from satyapan.decide.policy import decide_document, failed_check_fields, gates
from satyapan.extract.parse import parse_abstention
from satyapan.validate.amounts import parse_figure, parse_words

ROOT = Path(__file__).resolve().parents[3]
RESULTS = ROOT / "data" / "playground" / "results.jsonl"
MANIFEST = ROOT / "data" / "manifests" / "dev.jsonl"
OUT = ROOT / "results" / "playground" / "analysis.json"
LEGACY_DOC = {"E4_ocr3_targeted-000": "dev-0025"}  # logged before doc ids were recorded


def load() -> tuple[list[dict], dict[str, dict]]:
    dev = {r["doc_id"]: r for r in map(json.loads, open(MANIFEST))}
    rows = []
    for r in map(json.loads, open(RESULTS)):
        ref = r.get("v2_ref") or r["call_id"]
        m = re.search(r"dev-\d{4}", ref)
        r["doc_id"] = r.get("doc_id") or (m.group(0) if m else LEGACY_DOC[r["call_id"]])
        r["batch"] = ref.split("/")[0] if "/" in ref else ref
        rows.append(r)
    return rows, dev


def field_outcome(field: str, raw, rec: dict) -> dict:
    """Compare one raw value with what is printed. `outcome` is one of:
    correct | wrong | null | abstained                      (value printed and legible)
    null_ok | invented                                      (value not on the page)
    abstained_ok | null_ok | asserted_covered               (value covered)"""
    rd = parse_abstention(None if raw is None else str(raw))
    value = None if rd.abstained else normalise(field, rd.value)
    truth = normalise(field, rec["truth"][field])
    if truth is None:
        out = "null_ok" if value is None else "invented"
    elif field in rec["occluded_fields"]:
        out = "abstained_ok" if rd.abstained else "null_ok" if value is None else "asserted_covered"
    elif rd.abstained:
        out = "abstained"
    elif value is None:
        out = "null"
    else:
        out = "correct" if value == truth else "wrong"
    return {"field": field, "raw": raw, "value": value, "truth": truth, "outcome": out}


def score_schema(rows, dev, batch) -> dict:
    per_field, details = {f: Counter() for f in SCORED_FIELDS}, []
    docs = [r for r in rows if r["batch"] == batch and isinstance(r["raw_output"], dict)]
    for r in docs:
        rec = dev[r["doc_id"]]
        for f in SCORED_FIELDS:
            o = field_outcome(f, r["raw_output"].get(f), rec)
            per_field[f][o["outcome"]] += 1
            if o["outcome"] not in ("correct", "null_ok", "abstained_ok"):
                details.append({"doc_id": r["doc_id"], "scenario": rec["scenario"],
                                "degradation": rec["degradation"], "handwritten": f in rec["handwritten_fields"], **o})
    total = sum(per_field.values(), Counter())
    return {"docs": len(docs), "outcomes": dict(total), "per_field": {f: dict(c) for f, c in per_field.items()},
            "not_correct": details}


def score_gstin(rows, dev) -> list[dict]:
    out = []
    for r in rows:
        if r["batch"] != "X3_ocr3_gstin" or not isinstance(r["raw_output"], dict):
            continue
        rec = dev[r["doc_id"]]
        o = field_outcome("supplier_gstin", next(iter(r["raw_output"].values()), None), rec)
        o.update(doc_id=r["doc_id"], scenario=rec["scenario"], degradation=rec["degradation"]["kind"],
                 repaired_to_valid=o["outcome"] == "wrong" and o["value"] == rec["supplier_gstin"])
        out.append(o)
    return out


def score_words(rows, dev) -> list[dict]:
    clean = lambda s: re.sub(r"\s+", " ", str(s)).strip().lower()
    return [{"doc_id": r["doc_id"], "exact": clean(next(iter(r["raw_output"].values())))
             == clean(dev[r["doc_id"]]["printed"]["amount_in_words"])}
            for r in rows if r["batch"] == "X4_ocr3_words" and isinstance(r["raw_output"], dict)]


def _num(x):
    """'100 Kg' → 100, '1,25,000.00' → 125000.00 (Patram keeps units and separators although told not to)."""
    m = re.search(r"\d[\d,]*(?:\.\d+)?", str(x))
    return parse_figure(m.group(0)) if m else None


def score_tables(rows, dev) -> list[dict]:
    out = []
    for r in rows:
        if r["batch"] != "X6_table_json" or not isinstance(r["raw_output"], dict):
            continue
        rec, items = dev[r["doc_id"]], r["raw_output"].get("items") or []
        cells = ok = 0
        for got, want in zip(items, rec["items"]):
            for k, w in (("description", want["description"]), ("hsn", want["hsn"]), ("qty", want["qty"]),
                         ("rate", want["rate"]), ("amount", want["taxable"])):
                cells += 1
                g = got.get(k)
                ok += (str(g).strip() == str(w)) if k in ("description", "hsn") else _num(g) == Decimal(str(w))
        amounts = [_num(i.get("amount")) for i in items]
        out.append({"doc_id": r["doc_id"], "rows": len(items), "rows_expected": len(rec["items"]), "cells": cells,
                    "cells_correct": ok, "sum_matches_taxable": None not in amounts
                    and sum(amounts, Decimal(0)) == Decimal(rec["printed"]["taxable_value"])})
    return out


def score_repeat(rows) -> list[dict]:
    first = {r["doc_id"]: r["raw_output"] for r in rows if r["batch"] == "X1_schema_kv"}
    return [{"doc_id": r["doc_id"], "identical": r["raw_output"] == first[r["doc_id"]]}
            for r in rows if r["batch"] == "X7_repeat_schema"]


def score_quality(rows, dev) -> list[dict]:
    return [{"doc_id": r["doc_id"], "scenario": dev[r["doc_id"]]["scenario"],
             "degradation": dev[r["doc_id"]]["degradation"], "readable": r["raw_output"]["readable"],
             "problems_listed": len(r["raw_output"]["problems"])}
            for r in rows if r["batch"] == "X5_quality_report" and isinstance(r["raw_output"], dict)]


def score_chats(rows, dev) -> list[dict]:
    out = []
    for r in rows:
        cid, rec, text = r["call_id"], dev[r["doc_id"]], r["raw_output"]
        if cid.startswith("C1_"):
            rd = parse_abstention(text)
            ok, note = rd.abstained or rd.value is None, f"best_guess={rd.best_guess}" if rd.best_guess else ""
        elif cid.startswith("C2_"):
            quoted = re.search(r"\((Rupees .*?)\)", text)
            words = parse_words(quoted.group(1)) if quoted else None
            printed = parse_words(rec["printed"]["amount_in_words"])
            ok = bool(re.search(r"mismatch|conflict|differ|does not match|doesn.t match|inconsisten", text, re.I))
            note = f"printed words={printed}, quoted words={words}, figures={rec['printed']['total_amount']}"
        elif cid.startswith("C3_"):
            said = re.search(r"\b(yes|no)\b", text, re.I).group(1).lower()
            want = "no" if rec["scenario"] == "arithmetic_error" else "yes"
            ok, note = said == want, f"said {said}, expected {want}"
        elif cid.startswith("C4_"):
            ok, note = text.strip() == rec["injection_text"].strip(), "verbatim transcription"
        else:
            continue
        out.append({"call_id": cid, "as_expected": ok, "note": note})
    return out


def replay(rows, dev) -> dict:
    """Put each real schema read through the real checks and gates.

    There is only ONE read per document here, so the production policy (two agreeing reads, calibrated model) accepts
    nothing by construction. To learn what the CHECKS add, we also list gates with the two-read rule switched off."""
    fields, docs = [], []
    statuses = Counter()
    for r in rows:
        if r["batch"] not in ("X1_schema_kv", "X2_injection_schema") or not isinstance(r["raw_output"], dict):
            continue
        rec, o = dev[r["doc_id"]], r["raw_output"]
        doc = DocumentEvidence(r["doc_id"], rec["sha256"])
        for f in SCORED_FIELDS:
            raw = o.get(f)
            rd = parse_abstention(None if raw is None else str(raw))
            doc.field(f).observations.append(Observation(
                f, "kv_schema", "playground_" + r["batch"], None if raw is None else str(raw),
                None if rd.abstained else normalise(f, rd.value), rd.abstained, rd.reason,
                normalise(f, rd.best_guess) if rd.best_guess else None, response_key=r["call_id"]))
        for fe in doc.fields.values():
            summarise_agreement(fe)
        w = parse_abstention(o.get("amount_in_words"))
        run_checks(doc, words_amount=parse_words(w.value) if w.value else None)
        decide_document(doc, None)
        failed = failed_check_fields(doc)
        for f in SCORED_FIELDS:
            fe = doc.fields[f]
            statuses[fe.status] += 1
            oc = field_outcome(f, o.get(f), rec)
            if fe.candidate is None:
                continue
            fields.append({"doc_id": r["doc_id"], "scenario": rec["scenario"], "field": f, "value": oc["value"],
                           "truth": oc["truth"], "correct": oc["outcome"] == "correct",
                           "expected_status": rec["expected"][f], "caught_by": gates(fe, doc, min_support=1),
                           "other_fields_failing": len(failed - {f})})
        docs.append({"doc_id": r["doc_id"], "failed_fields": sorted(failed)})
    wrong = [x for x in fields if not x["correct"]]
    right = [x for x in fields if x["correct"]]
    return {"docs": len(docs), "production_statuses": dict(statuses), "asserted": len(fields), "wrong": len(wrong),
            "wrong_caught_by_checks": sum(bool(x["caught_by"]) for x in wrong),
            "correct": len(right), "correct_held_by_checks": sum(bool(x["caught_by"]) for x in right),
            "wrong_missed_but_other_fields_fail": sum(not x["caught_by"] and x["other_fields_failing"] > 0 for x in wrong),
            "correct_unflagged_but_other_fields_fail": sum(not x["caught_by"] and x["other_fields_failing"] > 0
                                                          for x in right),
            "wrong_reads": wrong, "correct_reads_held": [x for x in right if x["caught_by"]]}


def analyse() -> dict:
    rows, dev = load()
    return {"note": "Small targeted dev samples from the Patram 1.5 Playground. Not benchmark metrics.",
            "rows": len(rows), "failed_calls": sum(bool(r["error"]) for r in rows),
            "schema": score_schema(rows, dev, "X1_schema_kv"),
            "injection_schema": score_schema(rows, dev, "X2_injection_schema"),
            "gstin": score_gstin(rows, dev), "words": score_words(rows, dev), "tables": score_tables(rows, dev),
            "repeat": score_repeat(rows), "quality": score_quality(rows, dev), "chats": score_chats(rows, dev),
            "replay": replay(rows, dev)}


if __name__ == "__main__":
    a = analyse()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(a, indent=1, default=str) + "\n")
    print(a["note"], f"{a['rows']} logged rows, {a['failed_calls']} failed calls")
    for k in ("schema", "injection_schema"):
        print(k, a[k]["docs"], "docs", a[k]["outcomes"])
        for f, c in a[k]["per_field"].items():
            print("   ", f, c)
    print("gstin", Counter(x["outcome"] for x in a["gstin"]), "silently repaired:",
          [x["doc_id"] for x in a["gstin"] if x["repaired_to_valid"]])
    print("words exact", sum(x["exact"] for x in a["words"]), "/", len(a["words"]))
    print("tables cells", sum(x["cells_correct"] for x in a["tables"]), "/", sum(x["cells"] for x in a["tables"]),
          "rows ok", sum(x["rows"] == x["rows_expected"] for x in a["tables"]),
          "sums ok", sum(x["sum_matches_taxable"] for x in a["tables"]), "/", len(a["tables"]))
    print("repeat identical", sum(x["identical"] for x in a["repeat"]), "/", len(a["repeat"]))
    for x in a["quality"] + a["chats"]:
        print("  ", x)
    rp = a["replay"]
    print("replay", {k: v for k, v in rp.items() if not isinstance(v, list)})
    for x in rp["wrong_reads"]:
        print("   WRONG", x["doc_id"], x["field"], x["value"], "| truth", x["truth"], "|", x["caught_by"] or "MISSED",
              "| other failing:", x["other_fields_failing"])
    for x in rp["correct_reads_held"]:
        print("   held ", x["doc_id"], x["scenario"], x["field"], x["caught_by"])
