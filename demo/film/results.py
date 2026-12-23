"""Numbers for the results scene, computed from the stored evidence. Nothing is typed in by hand.
usage: .venv/bin/python demo/film/results.py  ->  demo/film/results.json"""
import copy, json, sys
from collections import Counter
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]
from satyapan.datagen.invoice import SCORED_FIELDS
from satyapan.decide.policy import RULES, decide_document
from satyapan.evaluate.runner import Runner
from satyapan.evaluate.systems import VARIANTS, b1, b3, is_wrong, satyapan_rows
from satyapan.release import certified
r = Runner()
split = "calib"
docs, recs, _ = r.load(split)
CHECKABLE = ["supplier_gstin", "buyer_gstin", "taxable_value", "total_tax", "total_amount"]
status = Counter(decide_document(d, RULES).fields[f].status for d in map(copy.deepcopy, docs) for f in SCORED_FIELDS)

def tally(rule):
    """Answers a baseline would accept on the five checkable fields, by the protocol's own definition of unsafe."""
    n = wrong = 0
    for d in docs:
        for f in CHECKABLE:
            ok, v, _ = rule(d.fields[f])
            n += ok
            wrong += ok and is_wrong(f, v, recs[d.doc_id])
    return {"n": n, "unsafe": wrong}

rows = [r for r in satyapan_rows(docs, recs, VARIANTS["S"]) if r.eligible]
assert all(r.field in CHECKABLE for r in rows) and len(rows) == status["ACCEPT"]
sat = {"n": len(rows), "unsafe": sum(r.wrong for r in rows)}
out = {"split": split, "documents": len(docs), "fields": sum(status.values()), "status": status,
       "patram_one_read": tally(b1), "patram_two_reads_agree": tally(b3), "satyapan": sat, "certified": certified(r.results),
       "templates": len({x["template"] for x in recs.values()}), "scenarios": Counter(x["scenario"] for x in recs.values())}
(Path(__file__).parent / "results.json").write_text(json.dumps(out, indent=1) + "\n")
print(json.dumps(out))
