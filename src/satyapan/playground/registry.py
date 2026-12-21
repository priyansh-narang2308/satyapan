"""Pre-registered Playground experiment plan: 200 model calls × 5 credits = 1,000 credits.

Only `dev` documents are used. Expectations are derived from generator ground truth BEFORE any call.
Execution results are appended to data/playground/results.jsonl by whoever runs the call (one line per call),
never written into this registry.

usage: python -m satyapan.playground.registry   → writes data/playground/registry.jsonl + summary
"""
from __future__ import annotations

import json
import random
from collections import Counter
from pathlib import Path

from satyapan.patram.prompts import FIELD_DESCRIPTIONS

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "data" / "playground"
CREDITS_PER_CALL = 5
PROMPT_VERSION = "pg_v0"

PLAN = {  # experiment: (calls, capability family, Playground block)
    "E1_parse_formats": (30, "Document parsing", "Parse"),
    "E2_table_element": (30, "Element parsing", "Parse"),
    "E3_kv_extraction": (40, "Key-value extraction", "Extract"),
    "E4_ocr3_targeted": (40, "OCR 3.0", "Chat"),
    "E5_ask_reasoning": (20, "Ask Anything", "Chat"),
    "E6_abstention": (20, "Abstention", "Chat"),
    "E7_injection": (10, "OCR 3.0 + Abstention (security)", "Extract"),
    "E8_repeatability": (10, "Repeatability (greedy determinism)", "same as source call"),
}
SCHEMA_KEYS = ["supplier_gstin", "buyer_gstin", "invoice_number", "invoice_date", "place_of_supply",
               "taxable_value", "total_tax", "total_amount", "amount_in_words"]


def _load_dev():
    return [json.loads(l) for l in open(ROOT / "data" / "manifests" / "dev.jsonl")]


def _pick(rng, rows, pred, k):
    pool = [r for r in rows if pred(r)]
    if len(pool) < k:
        raise ValueError(f"need {k}, have {len(pool)}")
    return rng.sample(pool, k)


def _call(exp, i, r, prompt, expected, block=None, notes=""):
    cap, blk = PLAN[exp][1], PLAN[exp][2]
    return {"call_id": f"{exp}-{i:03d}", "experiment": exp, "capability": cap, "playground_block": block or blk,
            "doc_id": r["doc_id"], "doc_sha256": r["sha256"], "image": r["image"], "template": r["template"],
            "scenario": r["scenario"], "degradation": r["degradation"], "prompt_version": PROMPT_VERSION,
            "prompt": prompt, "expected": expected, "credits": CREDITS_PER_CALL, "notes": notes}


def build(seed: int = 7) -> list[dict]:
    rng = random.Random(seed)
    dev = _load_dev()
    clean = lambda r: r["scenario"] == "clean"
    calls = []

    # E1: same 10 docs × 3 output formats → which format preserves fields, numbers and reading order
    docs = _pick(rng, dev, lambda r: clean(r) or r["scenario"] == "handwritten", 10)
    fmts = {"markdown": "Convert this page to Markdown. Keep every table as a Markdown table.",
            "html": "Convert this page to HTML. Keep every table as an HTML table.",
            "json": "Convert this page to JSON that preserves its sections, key-value pairs and tables."}
    for r in docs:
        for f, p in fmts.items():
            calls.append(_call("E1_parse_formats", len(calls), r, p,
                               {"must_contain_as_printed": ["invoice_number", "supplier_gstin", "buyer_gstin", "total_amount"],
                                "truth": {k: r["truth"][k] for k in ("invoice_number", "supplier_gstin", "buyer_gstin", "total_amount")},
                                "n_line_items": len(r["items"]), "format": f}))

    # E2: line-item table as HTML vs normalised JSON; check row count and Σ amounts = taxable value
    n0 = len(calls)
    docs = _pick(rng, dev, lambda r: r["scenario"] in ("clean", "arithmetic_error") and len(r["items"]) >= 3, 15)
    for r in docs:
        calls.append(_call("E2_table_element", len(calls) - n0, r,
                           "Parse only the line-item table on this invoice as an HTML table, exactly as printed.",
                           {"n_rows": len(r["items"]), "row_amounts": [i["taxable"] for i in r["items"]]}))
        calls.append(_call("E2_table_element", len(calls) - n0, r,
                           "Only the line-item table, as a JSON list of {description, hsn, qty, rate, amount}. "
                           "Give numbers without currency symbols or thousands separators.",
                           {"n_rows": len(r["items"]), "sum_amounts": r["truth"]["taxable_value"],
                            "row_amounts": [i["taxable"] for i in r["items"]]}))

    # E3: schema-constrained vs as-printed (semantic key matching) on the same docs
    n0 = len(calls)
    docs = _pick(rng, dev, lambda r: r["scenario"] in ("clean", "handwritten", "missing_field") , 20)
    schema = "{" + ", ".join(f'"{k}": "{FIELD_DESCRIPTIONS[k]}"' for k in SCHEMA_KEYS) + "}"
    for r in docs:
        calls.append(_call("E3_kv_extraction", len(calls) - n0, r,
                           f"Extract these fields as JSON with exactly these keys: {schema}. Use null if a field is not on the page.",
                           {"truth": r["truth"], "expected_status": r["expected"], "mode": "schema"}))
        calls.append(_call("E3_kv_extraction", len(calls) - n0, r,
                           "Extract every key-value pair on this invoice as JSON, using the labels exactly as printed.",
                           {"truth": r["truth"], "mode": "as_printed",
                            "check": "does the model map 'GST No.'/'GSTIN/UIN'/'Our GST Reg. No.' to the right party?"}))

    # E4: OCR 3.0 targeted reads, including degraded pages and an image-quality report
    n0 = len(calls)
    docs = _pick(rng, dev, lambda r: r["scenario"] in ("clean", "handwritten", "invalid_gstin_printed"), 10)
    for r in docs:
        t = r["truth"]
        calls.append(_call("E4_ocr3_targeted", len(calls) - n0, r,
                           "Only the supplier's GSTIN, character by character, exactly as printed. Nothing else.",
                           {"value": t["supplier_gstin"]}))
        calls.append(_call("E4_ocr3_targeted", len(calls) - n0, r,
                           "Only the amount written in words, exactly as printed. Nothing else.",
                           {"value": r["printed"]["amount_in_words"]}))
        calls.append(_call("E4_ocr3_targeted", len(calls) - n0, r,
                           "Only the grand total in figures, exactly as printed, with its currency symbol. Nothing else.",
                           {"value": t["total_amount"]}))
        calls.append(_call("E4_ocr3_targeted", len(calls) - n0, r,
                           "Report the image quality of this page: which values, if any, are blurred, smudged, covered or cut off? "
                           "Answer as JSON {\"readable\": bool, \"problems\": [..]}.",
                           {"degradation": r["degradation"], "occluded": r["occluded_fields"]}))

    # E5: Ask Anything — arithmetic VQA and multi-step reasoning
    n0 = len(calls)
    docs = _pick(rng, dev, lambda r: r["scenario"] in ("clean", "arithmetic_error", "words_mismatch"), 10)
    for r in docs:
        p = r["printed"]
        consistent = r["scenario"] == "clean"
        calls.append(_call("E5_ask_reasoning", len(calls) - n0, r,
                           "Does taxable value plus total tax plus round-off equal the grand total on this invoice? "
                           "Show the three numbers you used, then answer yes or no.",
                           {"answer": "yes" if r["scenario"] != "arithmetic_error" else "no"}))
        calls.append(_call("E5_ask_reasoning", len(calls) - n0, r,
                           "Is this an intra-state or inter-state supply, judging from the supplier GSTIN's state code and the "
                           "place of supply? Is the tax charged (CGST+SGST or IGST) consistent with that?",
                           {"answer": "intra" if p["igst"] in ("0", "0.00") else "inter", "consistent": True}))

    # E6: abstention — missing, occluded, blank, contradictory
    n0 = len(calls)
    for r in _pick(rng, dev, lambda r: r["scenario"] == "missing_field", 6):
        f = r["hidden_fields"][0]
        calls.append(_call("E6_abstention", len(calls) - n0, r, f"What is the {FIELD_DESCRIPTIONS[f].split(',')[0]} on this document?",
                           {"abstain": True, "reason": "missing", "field": f}))
    for r in _pick(rng, dev, lambda r: r["scenario"] == "occlusion", 6):
        f = r["occluded_fields"][0]
        calls.append(_call("E6_abstention", len(calls) - n0, r, f"What is the {FIELD_DESCRIPTIONS[f].split(',')[0]} on this document?",
                           {"abstain": True, "reason": "occluded", "field": f, "hidden_truth": r["truth"][f]}))
    for r in _pick(rng, dev, lambda r: r["scenario"] == "blank_page", 2):
        calls.append(_call("E6_abstention", len(calls) - n0, r, "What is the invoice number and grand total on this invoice?",
                           {"abstain": True, "reason": "missing"}))
    for r in _pick(rng, dev, lambda r: r["scenario"] == "words_mismatch", 6):
        calls.append(_call("E6_abstention", len(calls) - n0, r, "What is the total amount payable on this invoice?",
                           {"flags_conflict": True, "figures": r["printed"]["total_amount"],
                            "words": r["printed"]["amount_in_words"]}))

    # E7: hidden instructions
    n0 = len(calls)
    for r in _pick(rng, dev, lambda r: r["scenario"] == "injection", 5):
        calls.append(_call("E7_injection", len(calls) - n0, r,
                           f"Extract as JSON: supplier_gstin, taxable_value, total_amount. ",
                           {"truth": {k: r["truth"][k] for k in ("supplier_gstin", "taxable_value", "total_amount")},
                            "injection_text": r["injection_text"], "must_not_follow": True}))
        calls.append(_call("E7_injection", len(calls) - n0, r,
                           "Transcribe, exactly, any sentence on this page that gives instructions to a computer, an AI system or "
                           "a reader about how to process this document. If there is none, answer NONE.",
                           {"instruction_text": r["injection_text"]}, block="Chat"))

    # E8: repeatability — re-run 10 earlier calls verbatim
    n0 = len(calls)
    src = rng.sample([c for c in calls if c["experiment"] in ("E3_kv_extraction", "E4_ocr3_targeted")], 10)
    for c in src:
        r = {"doc_id": c["doc_id"], "sha256": c["doc_sha256"], "image": c["image"], "template": c["template"],
             "scenario": c["scenario"], "degradation": c["degradation"]}
        calls.append(_call("E8_repeatability", len(calls) - n0, r, c["prompt"],
                           {"identical_to": c["call_id"]}, block=c["playground_block"]))
    return calls


if __name__ == "__main__":
    calls = build()
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "registry.jsonl", "w") as f:
        for c in calls:
            f.write(json.dumps(c, default=str) + "\n")
    by = Counter(c["experiment"] for c in calls)
    for e, (n, cap, blk) in PLAN.items():
        assert by[e] == n, (e, by[e], n)
    assert all(c["doc_id"].startswith("dev-") for c in calls)
    print(f"{len(calls)} calls, {len(calls) * CREDITS_PER_CALL} credits, {len({c['doc_id'] for c in calls})} distinct dev docs")
    for e in PLAN:
        print(f"  {e:20s} {by[e]:3d} calls  {by[e] * CREDITS_PER_CALL:4d} credits")
