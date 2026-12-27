"""Numbers for the film, read from the stored reports. Nothing is typed in by hand. Fails if a report no longer says what the voice says.
usage: PYTHONPATH=src .venv/bin/python demo/film/results.py  ->  demo/film/results.json, demo/film/asked.json"""
import json
from pathlib import Path
from satyapan import deep
ROOT = Path(__file__).resolve().parents[2]; here = Path(__file__).parent
m = json.loads((ROOT / "presentation/metrics.json").read_text())
SETS = {"first": "first_certification", "second": "second_certification", "stress": "stress_test", "layouts": "unseen_layouts", "receipts": "receipts"}
out = {k: {"documents": m[v]["documents"], "upper95": m[v]["upper95"], **{s: {"n": x["accepted"], "of": x["of"], "unsafe": x["unsafe"]} for s, x in m[v]["systems"].items()}} for k, v in SETS.items()}
S = json.loads((ROOT / "results/certify2/metrics.json").read_text())["systems"]["S"]
out["all_fields"] = {"n": S["n_accepted_fields"], "of": S["n_fields"]}
recs = {r["doc_id"]: r for r in map(json.loads, open(ROOT / "data/manifests/deep.jsonl"))}
asked = []
for a in map(json.loads, open(ROOT / "results/deep/answers.jsonl")):
    p = recs[a["doc_id"]]["printed"]
    asked.append({"id": a["doc_id"], "figures": p["total_amount"], "words": str(deep.parse_words(p["amount_in_words"])), "said": a["answers"]["words"].split()[0].strip(".")})
g = lambda k, s="satyapan": (out[k][s]["n"], out[k][s]["unsafe"])
assert out["second"]["documents"] == 400 and m["second_certification"]["passed"] and g("second") == (1250, 0) and out["second"]["satyapan"]["of"] - 1250 == 750
assert g("second", "one_read")[1] == 300 and g("second", "two_reads")[1] == 207 and g("first")[1] == 2 and out["first"]["documents"] == 400
assert out["stress"]["documents"] == 140 and g("stress")[1] == 0 and out["layouts"]["documents"] == 250 and g("layouts")[1] == 1 and g("receipts") == (163, 9)
assert len(asked) == 8 and all(a["said"].upper() == "YES" for a in asked) and sum(float(a["figures"]) != float(a["words"]) for a in asked) == 4
(here / "results.json").write_text(json.dumps(out, indent=1) + "\n"); (here / "asked.json").write_text(json.dumps(asked, indent=1) + "\n"); print(json.dumps(out))
