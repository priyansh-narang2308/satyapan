"""Numbers and reads shown on the landing page, computed from the stored evidence and reports. Nothing is typed by hand.

usage: PYTHONPATH=src python scripts/build_site_data.py   (writes app/static/site/landing.json)
"""
import json
from pathlib import Path

from satyapan.datagen.invoice import SCORED_FIELDS
from satyapan.evaluate.runner import Runner
from satyapan.validate.gst import check_gstin

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "app/static/site/landing.json"
SAMPLE = "dev-0000"
FIVE = ("supplier_gstin", "buyer_gstin", "taxable_value", "total_tax", "total_amount")
RECEIPT = ("receipt_total", "receipt_subtotal", "receipt_tax")
SYSTEMS = ("B1", "B3", "S_no_checks", "S")
SETS = {"certify2": FIVE, "stress": FIVE, "test_heldout": FIVE, "cord_test": RECEIPT}


def scored(split: str, fields) -> dict:
    """Counts from the stored report of a set that was scored once."""
    rows = [x for x in map(json.loads, open(ROOT / "results" / split / "per_field.jsonl")) if x["field"] in fields]
    ours = [x for x in rows if x["system"] == "S"]
    count = lambda name: {"accepted": sum(x["accepted"] for x in rows if x["system"] == name),
                          "unsafe": sum(x["accepted"] and x["wrong_if_accepted"] for x in rows if x["system"] == name)}
    return {"documents": len({x["doc_id"] for x in ours}), "values": len(ours), "systems": {k: count(k) for k in SYSTEMS},
            "correct_values_sent_to_a_person": sum(not x["accepted"] and not x["wrong_if_accepted"] for x in ours)}


def data() -> dict:
    docs, _, _ = Runner(ROOT).load("dev")
    d = next(x for x in docs if x.doc_id == SAMPLE)
    gstins = {o.raw for o in d.fields["buyer_gstin"].observations}
    return {
        "sets": {k: scored(k, v) for k, v in SETS.items()},
        "sample": {"doc_id": SAMPLE, "words_amount": d.quality["words_amount"],
                   "reads": {f: {o.operation: o.raw for o in d.fields[f].observations} for f in SCORED_FIELDS},
                   "suggested": {f: d.fields[f].candidate for f in SCORED_FIELDS},
                   "gstin_check_digit_ok": {g: bool(check_gstin(g).checksum_ok) for g in sorted(gstins)}}}


if __name__ == "__main__":
    OUT.write_text(json.dumps(data(), indent=1, ensure_ascii=False) + "\n")
    print(OUT.read_text())
