"""Join the evidence of a split that was read in several Kaggle runs into results/evidence/<split>.jsonl.

usage: PYTHONPATH=src python scripts/merge_evidence.py --split certify2 part_a.jsonl part_b.jsonl
Every invoice in the manifest must be there exactly once, read from the listed image by the pinned Patram revision, with
one prompt version and the same settings. Otherwise nothing is written. Prints counts only: no answer is shown or scored.
"""
import argparse
import json
from pathlib import Path

from satyapan.evaluate.runner import Runner


def merge(run: Runner, split: str, parts: list[Path]) -> int:
    recs, out = run.manifest(split), run.evidence_path(split)
    if out.exists():
        raise SystemExit(f"{out} already exists; it is not overwritten")
    lines, settings = {}, set()
    for p in parts:
        for line in p.read_text().splitlines():
            d = json.loads(line)
            ev = d["evidence"]
            doc_id = ev["doc_id"]
            run._check_source(d["source"])
            if doc_id not in recs:
                raise SystemExit(f"{doc_id} in {p.name} is not in the {split} manifest")
            if doc_id in lines:
                raise SystemExit(f"{doc_id} was read twice; choosing one of two reads is not allowed")
            if ev["sha256"] != recs[doc_id]["sha256"]:
                raise SystemExit(f"{doc_id}: the evidence was read from a different image than the manifest lists")
            settings.add(json.dumps([d["prompt_version"], d["source"]], sort_keys=True))
            lines[doc_id] = line
    if len(settings) > 1:
        raise SystemExit("the parts were read with different prompts, settings or hardware:\n" + "\n".join(sorted(settings)))
    missing = [i for i in recs if i not in lines]
    if missing:
        raise SystemExit(f"{len(missing)} of {len(recs)} documents are missing, the first is {missing[0]}")
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".tmp")
    tmp.write_text("".join(lines[i] + "\n" for i in recs))
    tmp.replace(out)
    return len(lines)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", required=True)
    ap.add_argument("parts", nargs="+", type=Path)
    a = ap.parse_args()
    print(f"{merge(Runner(), a.split, a.parts)} documents joined, every one checked against the manifest")
