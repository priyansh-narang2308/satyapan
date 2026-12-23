"""Numbers and reads shown on the landing page, computed from the stored pilot evidence. Nothing is typed by hand.

usage: PYTHONPATH=src python scripts/build_site_data.py   (writes app/static/site/pilot.json)
"""
import json
from pathlib import Path

from satyapan.datagen.invoice import SCORED_FIELDS
from satyapan.evaluate.runner import Runner
from satyapan.evaluate.systems import BASELINES, VARIANTS, baseline_rows, satyapan_rows
from satyapan.validate.gst import check_gstin

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "app/static/site/pilot.json"
SAMPLE = "dev-0000"


def data() -> dict:
    docs, recs, _ = Runner(ROOT).load("dev")
    rows = {k: baseline_rows(docs, recs, BASELINES[k]) for k in ("B0", "B1", "B3")}
    rows["S"] = satyapan_rows(docs, recs, VARIANTS["S_registered"])
    d = next(x for x in docs if x.doc_id == SAMPLE)
    gstins = {o.raw for o in d.fields["buyer_gstin"].observations}
    return {
        "invoices": len(docs), "fields": len(rows["S"]),
        "systems": {k: {"through": sum(r.eligible for r in v), "unsafe": sum(r.eligible and r.wrong for r in v),
                        "invoices_affected": len({r.doc_id for r in v if r.eligible and r.wrong})} for k, v in rows.items()},
        "sample": {"doc_id": SAMPLE, "words_amount": d.quality["words_amount"],
                   "reads": {f: {o.operation: o.raw for o in d.fields[f].observations} for f in SCORED_FIELDS},
                   "suggested": {f: d.fields[f].candidate for f in SCORED_FIELDS},
                   "gstin_check_digit_ok": {g: bool(check_gstin(g).checksum_ok) for g in sorted(gstins)}}}


if __name__ == "__main__":
    OUT.write_text(json.dumps(data(), indent=1, ensure_ascii=False) + "\n")
    print(OUT.read_text())
