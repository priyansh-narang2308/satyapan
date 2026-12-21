"""Append one Playground run (as read back from the Playground's own run record) to data/playground/results.jsonl.

usage: python scripts/pg_log.py <batch_id> <credits_before> <run.json>
run.json: {"id","status","created","updated","credits_now","docs":[{"name","data",...}]}  (verbatim from /api/runs/<id>)
"""
import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
batch_id, before, path = sys.argv[1], int(sys.argv[2]), sys.argv[3]
suffix = sys.argv[4] if len(sys.argv) > 4 else ""  # e.g. "#amended" for a re-run under a registry amendment
run = json.loads(Path(path).read_text())
reg = json.loads((ROOT / "data/playground/registry_v2.json").read_text())
batch_ids = batch_id.split(",")
logged = {json.loads(l)["call_id"] for l in open(ROOT / "data/playground/results.jsonl")}
plans = [next(b for b in reg["batches"] if b["batch_id"] == x) for x in batch_ids]
surface = plans[0]["surface"]


def resolve(doc_id):
    for b in plans:
        if doc_id in {d["doc_id"] for d in b["docs"]} and f"{b['batch_id']}/{doc_id}{suffix}" not in logged:
            logged.add(f"{b['batch_id']}/{doc_id}{suffix}")
            return b["batch_id"]
    raise SystemExit(f"{doc_id} not planned (or already logged) for {batch_ids}")
lat = (datetime.fromisoformat(run["updated"]) - datetime.fromisoformat(run["created"])).total_seconds()
n = len(run["docs"])
with open(ROOT / "data/playground/results.jsonl", "a") as f:
    for d in run["docs"]:
        doc_id = d["name"].removesuffix(".png")
        bid = resolve(doc_id)
        f.write(json.dumps({"call_id": f"{bid}/{doc_id}{suffix}", "registry": "pg_v2", "surface": surface,
                            "run_id": run["id"], "ran_at": run["created"], "raw_output": d.get("data"),
                            "missing": d.get("missing"), "notes": d.get("notes"),
                            "run_latency_s": round(lat, 3), "run_docs": n,
                            "credits_before_run": before, "credits_after_run": run["credits_now"],
                            "credits_per_doc": (before - run["credits_now"]) / n, "error": d.get("error")}) + "\n")
print(f"{batch_id}: logged {n} docs, run {run['id'][:8]}, {before}->{run['credits_now']} credits, {lat:.1f}s")
