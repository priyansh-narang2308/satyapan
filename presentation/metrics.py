"""Every number on the slides, computed from the stored evidence. Nothing is typed in by hand.
usage: PYTHONPATH=src:. .venv/bin/python presentation/metrics.py  ->  presentation/metrics.json"""
import copy, json
from collections import Counter
from pathlib import Path

from satyapan.datagen.invoice import SCORED_FIELDS
from satyapan.decide.policy import RULES, decide_document
from satyapan.evaluate.runner import Runner
from satyapan.evaluate.systems import VARIANTS, b0, b1, b2, b3, baseline_rows, satyapan_rows
from satyapan.release import certified

HERE = Path(__file__).resolve().parent
r = Runner()
docs, recs, _ = r.load("calib")
FIVE = ["supplier_gstin", "buyer_gstin", "taxable_value", "total_tax", "total_amount"]
N5 = len(docs) * len(FIVE)


def tally(rows):
    a = [x for x in rows if x.eligible and x.field in FIVE]
    bad = [x for x in a if x.wrong]
    return {"accepted": len(a), "of": N5, "unsafe": len(bad), "invoices_with_unsafe": len({x.doc_id for x in bad})}


def kind(x):  # why accepting this value would be unsafe
    e = recs[x.doc_id]["expected"][x.field]
    return "misread" if e == "ACCEPT" else recs[x.doc_id]["scenario"]


one, two = baseline_rows(docs, recs, b1), baseline_rows(docs, recs, b3)
S = satyapan_rows(docs, recs, VARIANTS["S"])
lp = sorted((x for x in baseline_rows(docs, recs, b2) if x.eligible and x.score is not None and x.field in FIVE), key=lambda x: x.score)
curve, bad = [], 0
for i, x in enumerate(lp, 1):
    bad += x.wrong
    if i % 25 == 0 or i == len(lp):
        curve.append([i, bad])
decided = [decide_document(copy.deepcopy(d), RULES) for d in docs]
status = Counter(d.fields[f].status for d in decided for f in SCORED_FIELDS)
by_field = {f: Counter(d.fields[f].status for d in decided) for f in SCORED_FIELDS}
manifest = lambda s: [json.loads(l) for l in open(r.root / "data/manifests" / f"{s}.jsonl")]
splits = {s: {"n": len(m), "templates": sorted({x["template"] for x in m}), "scenarios": Counter(x["scenario"] for x in m),
              "damage": Counter(x["degradation"]["kind"] for x in m)}
          for s in ("dev", "calib", "certify", "test_heldout", "stress") for m in [manifest(s)]}
out = {"split": "calib", "documents": len(docs), "fields": len(docs) * len(SCORED_FIELDS), "status": status, "by_field": by_field,
       "systems": {"raw": tally(baseline_rows(docs, recs, b0)), "one_read": tally(one), "two_reads": tally(two),
                   "no_checks": tally(satyapan_rows(docs, recs, VARIANTS["S_no_checks"])), "satyapan": tally(S)},
       "unsafe_kinds_one_read": Counter(kind(x) for x in one if x.eligible and x.field in FIVE and x.wrong),
       "unsafe_kinds_two_reads": Counter(kind(x) for x in two if x.eligible and x.field in FIVE and x.wrong),
       "confidence_curve": curve, "splits": splits, "certified": certified(r.results),
       "correct_values_held_for_review": sum(1 for x in S if x.field in FIVE and not x.eligible and not x.wrong)}
(HERE / "metrics.json").write_text(json.dumps(out, indent=1) + "\n")
print(json.dumps(out))
