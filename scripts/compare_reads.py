"""Compare the raw answers of two runs over the same prompts, for example without and with image reuse.

usage: python scripts/compare_reads.py <reference raw_cache> <new raw_cache>
Exit code 1 if any answer text differs or if the runs share no prompts.
"""
import json
import sys
from pathlib import Path


def compare(ref: Path, new: Path) -> dict:
    a, b = ({p.name: json.loads(p.read_text()) for p in Path(d).rglob("*.json")} for d in (ref, new))
    both = sorted(a.keys() & b.keys())
    changed = [{"prompt_id": a[k]["prompt_id"], "ref": a[k]["text"], "new": b[k]["text"]}
               for k in both if a[k]["text"] != b[k]["text"]]
    gaps = [abs(x - y) for k in both if a[k]["tokens"] == b[k]["tokens"]
            for x, y in zip(a[k]["token_logprobs"] or [], b[k]["token_logprobs"] or [])]
    return {"compared": len(both), "only_in_ref": len(a.keys() - b.keys()), "only_in_new": len(b.keys() - a.keys()),
            "changed_answers": changed, "max_logprob_gap": max(gaps, default=None),
            "seconds_ref": round(sum(a[k]["latency_s"] for k in both), 1),
            "seconds_new": round(sum(b[k]["latency_s"] for k in both), 1)}


if __name__ == "__main__":
    r = compare(Path(sys.argv[1]), Path(sys.argv[2]))
    print(json.dumps(r, indent=1, ensure_ascii=False))
    sys.exit(bool(r["changed_answers"]) or not r["compared"])
