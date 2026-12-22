"""Describe a small pilot: read accuracy per channel, abstention, calls, and what the gates would do.
Counts only. A pilot is for finding problems. It is not calibration and gives no metric.

usage: python -m satyapan.evaluate.pilot_report [--split dev] [--results results]
"""
from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from satyapan.datagen.invoice import SCORED_FIELDS
from satyapan.decide.evidence import DocumentEvidence, normalise
from satyapan.decide.policy import gates

ROOT = Path(__file__).resolve().parents[3]


def outcome(o, field: str, rec: dict) -> str:
    truth = normalise(field, rec["truth"][field])
    if truth is None:
        return "invented" if o.asserts_value else "ok_absent"
    if field in rec["occluded_fields"]:
        return "asserted_covered" if o.asserts_value else "ok_covered"
    if o.abstained:
        return "abstained"
    return "null_or_unparsed" if o.normalised is None else "correct" if o.normalised == truth else "wrong"


def report(docs: list[DocumentEvidence], recs: dict) -> dict:
    ch, by_field, problems, gate = defaultdict(Counter), defaultdict(Counter), [], Counter()
    why, passing_wrong, held_ok = Counter(), [], 0
    for d in docs:
        rec = recs[d.doc_id]
        for f in SCORED_FIELDS:
            fe, truth = d.fields[f], normalise(f, rec["truth"][f])
            for o in fe.observations:
                k = outcome(o, f, rec)
                ch[o.operation][k] += 1
                by_field[f"{o.operation}/{f}"][k] += 1
                if k not in ("correct", "ok_absent", "ok_covered"):
                    problems.append({"doc": d.doc_id, "scenario": rec["scenario"],
                                     "degradation": rec["degradation"]["kind"], "field": f, "op": o.operation,
                                     "outcome": k, "raw": o.raw, "truth": truth})
            g = gates(fe, d)
            safe = rec["expected"][f] == "ACCEPT" and fe.candidate == truth
            if fe.candidate is None:
                gate["no_value"] += 1
            elif g:
                gate["held_correct" if safe else "held_unsafe"] += 1
                if safe:
                    why.update(x.split(":")[0] if not x.startswith("check") else x for x in g)
            else:
                gate["passes_gates_correct" if safe else "passes_gates_UNSAFE"] += 1
                if not safe:
                    passing_wrong.append({"doc": d.doc_id, "field": f, "candidate": fe.candidate, "truth": truth,
                                          "expected": rec["expected"][f]})
    return {"docs": len(docs), "channels": {k: dict(v) for k, v in ch.items()},
            "by_field": {k: dict(v) for k, v in sorted(by_field.items())}, "gates": dict(gate),
            "why_correct_fields_were_held": dict(why.most_common()), "unsafe_passing_gates": passing_wrong,
            "logprobs_present": all(o.logprob_mean is not None for d in docs for fe in d.fields.values()
                                    for o in fe.observations),
            "doc_type_right": sum(d.doc_type.get("is_tax_invoice") == (recs[d.doc_id]["title"] == "TAX INVOICE")
                                  for d in docs if recs[d.doc_id]["scenario"] != "blank_page"),
            "instructions": [(d.doc_id, recs[d.doc_id]["scenario"], d.instructions_found) for d in docs
                             if d.instructions_found or recs[d.doc_id]["injection_text"]],
            "flags": dict(Counter(x for d in docs for x in d.flags)), "problems": problems}


if __name__ == "__main__":
    from satyapan.evaluate.runner import Runner
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="dev")
    ap.add_argument("--results", default=str(ROOT / "results"))
    a = ap.parse_args()
    r = Runner(results=Path(a.results))
    docs, recs, prompts = r.load(a.split)
    rep = {"split": a.split, "prompt_version": prompts, **report(docs, recs)}
    (Path(a.results) / f"pilot_{a.split}.json").write_text(json.dumps(rep, indent=1) + "\n")
    for k, v in rep.items():
        if k == "problems":
            print("problems:")
            for x in v:
                print("  ", x)
        else:
            print(k, json.dumps(v, ensure_ascii=False))
