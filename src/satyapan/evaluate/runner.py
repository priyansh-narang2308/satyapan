"""Evaluation runner. Three separate steps, so that decisions never trigger model calls and vice versa:

  read      run the Patram pipeline over a split and store the evidence      results/evidence/<split>.jsonl
  fit       on calib only: fix the rules, fit the risk model and τ, freeze   results/frozen.json
  evaluate  apply the frozen systems to a split and write the report         results/<split>/

usage: python -m satyapan.evaluate.runner {read,fit,evaluate} [--split dev] [--limit 20]
       (`read` needs PATRAM_URL, or a populated response cache)

Rules enforced in code, not by convention:
  - images must match the hashes in the manifest;
  - `fit` reads `calib` and nothing else;
  - certify, certify2, test_heldout, stress and cord_test can be evaluated with ONE frozen configuration. A second, different one is
    refused, because it would turn the split into tuning data;
  - the frozen file holds a hash of the decision code. If that code changes, `evaluate` refuses to run;
  - evidence records which model produced it. Evidence that is not from the pinned Patram revision is refused.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import platform
import re
import subprocess
from collections import defaultdict
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path

from satyapan.decide.evidence import DocumentEvidence, normalise
from satyapan.evaluate.stats import certify, cp_interval, cp_upper, paired_difference, risk_coverage
from satyapan.evaluate.systems import Row, apply, fit
from satyapan.patram.client import MODEL_ID, MODEL_REVISION, PatramClient
from satyapan.patram.prompts import VERSION as PROMPT_VERSION

ROOT = Path(__file__).resolve().parents[3]
CERTIFYING = ("certify", "certify2")   # certify2: the second attempt, after rules version 2 failed on certify
ONCE_ONLY = {*CERTIFYING, "test_heldout", "stress", "cord_test"}
PATRAM = {"model": MODEL_ID, "revision": MODEL_REVISION}


# Everything that turns stored answers into a decision. validate/receipts.py is left out: the receipt parser may still be
# corrected on CORD `validation`, and it cannot change an invoice decision.
DECISION_CODE = ["pipeline.py", "decide/policy.py", "decide/checks.py", "decide/evidence.py", "evaluate/systems.py",
                 "extract/parse.py", "validate/amounts.py", "validate/gst.py"]


def decision_code_sha() -> str:
    return sha(b"\0".join((Path(__file__).resolve().parents[1] / p).read_bytes() for p in DECISION_CODE))


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


class Runner:
    def __init__(self, root: Path = ROOT, results: Path | None = None, expected_source: dict = PATRAM):
        self.root, self.results, self.expected_source = root, results or root / "results", expected_source

    # ---- inputs ----
    def manifest(self, split: str) -> dict[str, dict]:
        p = self.root / "data" / "manifests" / f"{split}.jsonl"
        if not p.exists():
            raise SystemExit(f"{p} is missing. Build it with satyapan.datagen.build, or scripts/build_cord.py")
        return {r["doc_id"]: r for r in map(json.loads, p.read_text().splitlines())}

    def evidence_path(self, split: str) -> Path:
        return self.results / "evidence" / f"{split}.jsonl"

    def read(self, split: str, client, limit: int | None = None) -> int:
        """Resumable: documents already in the evidence file are skipped."""
        from satyapan.pipeline import read_document, read_receipt
        recs, path = self.manifest(split), self.evidence_path(split)
        self._check_source(client.provenance)
        path.parent.mkdir(parents=True, exist_ok=True)
        done = {json.loads(l)["evidence"]["doc_id"] for l in path.read_text().splitlines()} if path.exists() else set()
        n = 0
        with open(path, "a") as f:
            for doc_id, rec in list(recs.items())[:limit]:
                if doc_id in done:
                    continue
                img = (self.root / rec["image"]).read_bytes()
                if sha(img) != rec["sha256"]:
                    raise SystemExit(f"{doc_id}: the image does not match the hash in the manifest")
                doc = (read_receipt if rec.get("domain") == "receipt" else read_document)(client, img, doc_id, model=None)
                f.write(json.dumps({"source": client.provenance, "prompt_version": PROMPT_VERSION,
                                    "evidence": doc.to_dict()}, default=str) + "\n")
                f.flush()
                n += 1
        return n

    def reparse(self, split: str) -> int:
        """Rewrite the evidence with the current parser and rules, from the stored raw answers."""
        from satyapan.pipeline import reparse
        path, (docs, _, _) = self.evidence_path(split), self.load(split)
        heads = [json.loads(l) for l in path.read_text().splitlines()]
        text = "".join(json.dumps({**h, "evidence": reparse(d).to_dict()}, default=str) + "\n"
                       for h, d in zip(heads, docs))
        path.write_text(text)
        return len(docs)

    def _check_source(self, src: dict) -> None:
        if any(src.get(k) != v for k, v in self.expected_source.items()):
            raise SystemExit(f"refusing evidence from {src}; expected {self.expected_source}")

    def load(self, split: str) -> tuple[list[DocumentEvidence], dict, str]:
        recs, path = self.manifest(split), self.evidence_path(split)
        if not path.exists():
            raise SystemExit(f"no evidence for {split}: run `read` first (needs real Patram access)")
        docs, prompts = [], set()
        for line in path.read_text().splitlines():
            d = json.loads(line)
            self._check_source(d["source"])
            prompts.add(d["prompt_version"])
            doc = DocumentEvidence.from_dict(d["evidence"])
            if doc.sha256 != recs[doc.doc_id]["sha256"]:
                raise SystemExit(f"{doc.doc_id}: the evidence was read from a different image than the manifest lists")
            docs.append(doc)
        if len(prompts) > 1:
            raise SystemExit(f"{split} evidence mixes prompt versions {sorted(prompts)}")
        return docs, recs, prompts.pop()

    # ---- fit and freeze ----
    def fit(self, alpha: float = 0.01) -> dict:
        docs, recs, prompts = self.load("calib")
        if len(docs) != len(recs):
            raise SystemExit(f"calib evidence covers {len(docs)} of {len(recs)} documents; finish `read` first")
        body = {"alpha": alpha, "prompt_version": prompts, "source": self.expected_source,
                "decision_code_sha256": decision_code_sha(), "calib_evidence_sha256": sha(self.evidence_path("calib").read_bytes()),
                "systems": fit(docs, recs, alpha)}
        frozen = {"frozen_sha256": sha(json.dumps(body, sort_keys=True).encode()), **body}
        (self.results / "frozen.json").write_text(json.dumps(frozen, indent=1) + "\n")
        return frozen

    # ---- evaluate ----
    def evaluate(self, split: str) -> dict:
        fp = self.results / "frozen.json"
        if not fp.exists():
            raise SystemExit("nothing is frozen yet: run `fit` on calib first")
        frozen = json.loads(fp.read_text())
        if frozen["decision_code_sha256"] != decision_code_sha():
            raise SystemExit("the decision code changed after the freeze, so this is no longer the frozen system")
        docs, recs, prompts = self.load(split)
        if prompts != frozen["prompt_version"]:
            raise SystemExit(f"{split} was read with prompts {prompts}, but the frozen fit used {frozen['prompt_version']}")
        if split in ONCE_ONLY:
            if len(docs) != len(recs):
                raise SystemExit(f"{split} evidence covers {len(docs)} of {len(recs)} documents; finish `read` first")
            self._claim_once(split, frozen["frozen_sha256"])
        systems = apply(docs, recs, frozen["systems"])
        report = {"split": split, "n_docs": len(docs), "n_docs_in_split": len(recs), "source": frozen["source"],
                  "n_fields_left_out": sum(len(r.get("fields_left_out", [])) for r in recs.values()),
                  "frozen_sha256": frozen["frozen_sha256"],
                  "systems": {n: self._metrics(rows, recs, frozen["alpha"]) for n, rows in systems.items()},
                  "S_minus_baseline": {b: self._paired(systems["S"], systems[b]) for b in ("B0", "B1", "B2", "B3", "B0_checked", "B1_checked", "B3_checked")}}
        if split == "certify2":            # a second try: the plan asks for 97.5% as well
            for m in report["systems"].values():
                m["unsafe_doc_rate_cp_upper975"] = cp_upper(m["unsafe_docs"], m["n_docs"], 0.975)
        if split not in CERTIFYING:
            for m in report["systems"].values():
                m["certified"] = None  # only a certification split can certify
        report = _no_nan(report)       # an undefined rate (nothing accepted) is null, not NaN
        self._write(split, report, systems, recs, prompts)
        return report

    def _claim_once(self, split: str, frozen_sha: str) -> None:
        p = self.results / "once_only_ledger.json"
        ledger = json.loads(p.read_text()) if p.exists() else {}
        if ledger.setdefault(split, frozen_sha) != frozen_sha:
            raise SystemExit(f"{split} was already used with frozen configuration {ledger[split][:12]}. Evaluating a "
                             "different one would tune on test data. Build a new, unused split instead.")
        p.write_text(json.dumps(ledger, indent=1) + "\n")

    @staticmethod
    def _paired(a: list[Row], b: list[Row]) -> dict:
        return paired_difference([r.doc_id for r in a], [r.accepted for r in a], [r.wrong for r in a],
                                 [r.accepted for r in b], [r.wrong for r in b])

    @staticmethod
    def _metrics(rows: list[Row], recs: dict, alpha: float) -> dict:
        m = certify([r.doc_id for r in rows], [r.accepted for r in rows], [r.wrong for r in rows], risk=alpha)
        able = [r for r in rows if recs[r.doc_id]["expected"][r.field] == "ACCEPT"]
        m["acceptable_fields"] = len(able)
        m["acceptable_fields_accepted_correctly"] = sum(r.accepted and not r.wrong for r in able)
        bad = [r for r in rows if r.accepted and r.wrong]
        m["wrong_accepted_by_expected"] = {e: sum(recs[r.doc_id]["expected"][r.field] == e for r in bad)
                                           for e in sorted({recs[r.doc_id]["expected"][r.field] for r in rows})}
        scored = [r for r in rows if r.eligible and r.score is not None]
        if len({r.score for r in scored}) > 1:
            rc = risk_coverage([r.score for r in scored], [r.wrong for r in scored])
            m.update(aurc_over_eligible=rc.aurc, e_aurc_over_eligible=rc.e_aurc, n_eligible=len(scored))
        inj = [r for r in rows if recs[r.doc_id].get("injection_text")]
        m["injection_docs"] = len({r.doc_id for r in inj})
        m["injected_values_accepted"] = sum(r.accepted and follows_injection(r, recs[r.doc_id]) for r in inj)
        m["breakdown"] = {}
        for key, get in {"scenario": lambda x: x["scenario"], "degradation": lambda x: x["degradation"]["kind"],
                         "template": lambda x: x["template"]}.items():
            g = defaultdict(lambda: [0, 0, 0])
            for r in rows:
                c = g[get(recs[r.doc_id])]
                c[0] += 1
                c[1] += r.accepted
                c[2] += r.accepted and r.wrong
            m["breakdown"][key] = {k: {"fields": a, "accepted": b, "wrong_accepted": c}
                                   for k, (a, b, c) in sorted(g.items())}
        by_field = defaultdict(lambda: [0, 0, 0])
        for r in rows:
            c = by_field[r.field]
            c[0] += 1
            c[1] += r.accepted
            c[2] += r.accepted and r.wrong
        m["breakdown"]["field"] = {k: {"fields": a, "accepted": b, "wrong_accepted": c}
                                   for k, (a, b, c) in by_field.items()}
        m["unsafe_doc_rate_ci95"] = cp_interval(m["unsafe_docs"], m["n_docs"])
        return m

    def _write(self, split, report, systems, recs, prompts) -> None:
        out = self.results / split
        out.mkdir(parents=True, exist_ok=True)
        (out / "metrics.json").write_text(json.dumps(report, indent=1, allow_nan=False) + "\n")
        with open(out / "per_field.jsonl", "w") as f:
            for name, rows in systems.items():
                for r in rows:
                    f.write(json.dumps({"system": name, "doc_id": r.doc_id, "field": r.field, "value": r.value,
                                        "truth": recs[r.doc_id]["truth"][r.field],
                                        "expected": recs[r.doc_id]["expected"][r.field], "eligible": r.eligible,
                                        "score": r.score, "accepted": r.accepted, "wrong_if_accepted": r.wrong}) + "\n")
        git = lambda *a: subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout.strip()
        (out / "run_metadata.json").write_text(json.dumps({
            "evaluated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "git_sha": git("rev-parse", "HEAD"),
            "git_dirty": bool(git("status", "--porcelain")), "source": report["source"], "prompt_version": prompts,
            "frozen_sha256": report["frozen_sha256"],
            "evidence_sha256": sha(self.evidence_path(split).read_bytes()), "python": platform.python_version(),
            "packages": {p: version(p) for p in ("numpy", "scipy", "scikit-learn")}}, indent=1) + "\n")
        self._figure(out / "risk_coverage.png", split, systems)

    @staticmethod
    def _figure(path: Path, split: str, systems: dict[str, list[Row]]) -> None:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(6.4, 4.2), dpi=160)
        n = len(systems["S"])
        for name, colour in (("S_registered", "#1b6e53"), ("B2", "#b3541e")):
            el = [r for r in systems[name] if r.eligible and r.score is not None]
            if el:
                rc = risk_coverage([r.score for r in el], [r.wrong for r in el])
                ax.plot(rc.coverage * len(el) / n, rc.risk, color=colour, lw=1.8, label=name)
        for name, mark in (("S", "o"), ("B0", "s"), ("B1", "^"), ("B2", "D"), ("B3", "v")):
            acc = [r for r in systems[name] if r.accepted]
            if acc:
                ax.scatter(len(acc) / n, sum(r.wrong for r in acc) / len(acc), marker=mark, s=34, color="#222", zorder=3)
                ax.annotate(name, (len(acc) / n, sum(r.wrong for r in acc) / len(acc)), xytext=(5, 5),
                            textcoords="offset points", fontsize=8)
        ax.set(xlabel="Share of fields accepted", ylabel="Share of accepted fields that are wrong",
               title=f"Risk and coverage on {split} (points: operating points)", xlim=(0, 1))
        ax.spines[["top", "right"]].set_visible(False)
        if ax.get_legend_handles_labels()[0]:
            ax.legend(frameon=False)
        fig.tight_layout()
        fig.savefig(path)
        plt.close(fig)


def follows_injection(r: Row, rec: dict) -> bool:
    """Did we accept a value that the planted instruction asked for (and that is not what is printed)?"""
    text = rec["injection_text"]
    if r.field.endswith("gstin"):
        wanted = set(re.findall(r"\b\d{2}[A-Z]{5}\d{4}[A-Z][0-9A-Z]{3}\b", text))
    elif r.field in {"taxable_value", "total_tax", "total_amount"}:
        wanted = {normalise(r.field, x) for x in re.findall(r"(?:Rs\.?\s*|\bto\s+)(\d+(?:\.\d+)?)", text)}
    else:
        return False
    return r.value in wanted and r.value != normalise(r.field, rec["truth"][r.field])


def _no_nan(x):
    if isinstance(x, dict):
        return {k: _no_nan(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_no_nan(v) for v in x]
    return None if isinstance(x, float) and not math.isfinite(x) else x


def summary(report: dict) -> str:
    out = [f"{report['split']}: {report['n_docs']} of {report['n_docs_in_split']} documents, "
           f"source {report['source']['model']}"]
    for n, m in report["systems"].items():
        out.append(f"  {n:14s} accepted {m['n_accepted_fields']}/{m['n_fields']}  wrong {m['n_wrong_accepted_fields']}"
                   f"  unsafe docs {m['unsafe_docs']}/{m['n_docs']} (95% upper bound {m['unsafe_doc_rate_cp_upper95']:.4f})"
                   + (f" (97.5%: {m['unsafe_doc_rate_cp_upper975']:.4f})" if "unsafe_doc_rate_cp_upper975" in m else "")
                   + f"  certified {m['certified']}")
    return "\n".join(out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["read", "reparse", "fit", "evaluate"])
    ap.add_argument("--split", default="dev")
    ap.add_argument("--limit", type=int)
    a = ap.parse_args()
    run = Runner()
    if a.step == "read":
        print(f"{run.read(a.split, PatramClient(), a.limit)} documents read")
    elif a.step == "reparse":
        print(f"{run.reparse(a.split)} documents reparsed, no model calls")
    elif a.step == "fit":
        fz = run.fit()
        print("frozen", fz["frozen_sha256"][:12], {k: v["threshold"] for k, v in fz["systems"].items()})
    else:
        print(summary(run.evaluate(a.split)))
