"""Decision policy: hard gates → explainable risk model → frozen threshold.

ACCEPT           sufficient verified evidence, no gate triggered, calibrated risk ≤ frozen τ.
SEND_FOR_REVIEW  an identifiable candidate exists but evidence is conflicting, uncertain or incomplete.
ABSTAIN          no reliable value: missing, unreadable or unsupported.

Logprobs, agreement and model-stated confidence are PREDICTORS fed to the risk model; they are never used
directly as probabilities of correctness.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from satyapan.decide.evidence import RECEIPT_FIELDS, DocumentEvidence, FieldEvidence, summarise_agreement

ACCEPT, REVIEW, ABSTAIN = "ACCEPT", "SEND_FOR_REVIEW", "ABSTAIN"
FIELD_TYPES = ["gstin", "amount", "date", "number", "state"]


def field_type(name: str) -> str:
    if name.endswith("gstin"):
        return "gstin"
    if name in {"taxable_value", "total_tax", "total_amount", *RECEIPT_FIELDS}:
        return "amount"
    return {"invoice_date": "date", "invoice_number": "number", "place_of_supply": "state"}.get(name, "number")


def failed_check_fields(doc: DocumentEvidence) -> set[str]:
    """Fields whose own (primary) check failed."""
    return {f for f, fe in doc.fields.items()
            if any(c.passed is False and "(supporting)" not in c.name for c in fe.checks)}


def features(fe: FieldEvidence, doc: DocumentEvidence) -> dict:
    a = fe.agreement
    sup = [o for o in fe.observations if o.asserts_value and o.normalised == fe.candidate]
    lps = [o.logprob_mean for o in sup if o.logprob_mean is not None]
    lmins = [o.logprob_min for o in sup if o.logprob_min is not None]
    prim = [c for c in fe.checks if "(supporting)" not in c.name]
    supp = [c for c in fe.checks if "(supporting)" in c.name]
    q = doc.quality or {}
    f = {
        "support_frac": a.get("support", 0) / max(a.get("n_observations", 1), 1),
        "n_distinct": a.get("distinct_values", 0),
        "any_abstain": float(a.get("n_abstained", 0) > 0),
        "any_null": float(a.get("n_null", 0) > 0),
        "lp_mean": min(lps) if lps else 0.0,
        "lp_min": min(lmins) if lmins else 0.0,
        "lp_missing": float(not lps),
        "primary_pass": sum(c.passed is True for c in prim),
        "primary_na": sum(c.passed is None for c in prim),
        "supporting_fail": sum(c.passed is False for c in supp),
        "supporting_pass": sum(c.passed is True for c in supp),
        "quality_flagged": float(fe.field in " ".join(q.get("patram_problems", [])).lower().replace(" ", "_")),
        "blur_log": math.log1p(q.get("laplacian_var", 0.0)),
        "skew_abs": abs(q.get("skew_deg", 0.0)),
        # Misreads cluster on bad pages (Playground dev-0147, dev-0029): failures elsewhere raise this field's risk.
        "other_fields_failing": float(len(failed_check_fields(doc) - {fe.field})),
        "instructions_on_page": float(bool(doc.instructions_found)),
    }
    for t in FIELD_TYPES:
        f[f"type_{t}"] = float(field_type(fe.field) == t)
    return f


@dataclass
class RiskModel:
    names: list[str]
    mean: np.ndarray
    scale: np.ndarray
    coef: np.ndarray
    intercept: float
    threshold: float | None = None   # frozen τ (selected on calib)

    def score(self, feats: dict) -> tuple[float, list]:
        x = (np.array([feats.get(n, 0.0) for n in self.names]) - self.mean) / self.scale
        z = float(self.intercept + x @ self.coef)
        contrib = sorted(zip(self.names, (x * self.coef).tolist()), key=lambda t: -abs(t[1]))[:5]
        return 1 / (1 + math.exp(-z)), [(n, round(c, 3)) for n, c in contrib]

    def save(self, path: Path) -> None:
        path.write_text(json.dumps({"names": self.names, "mean": self.mean.tolist(), "scale": self.scale.tolist(),
                                    "coef": self.coef.tolist(), "intercept": self.intercept,
                                    "threshold": self.threshold}, indent=2))

    @classmethod
    def load(cls, path: Path) -> "RiskModel":
        d = json.loads(path.read_text())
        return cls(d["names"], np.array(d["mean"]), np.array(d["scale"]), np.array(d["coef"]),
                   d["intercept"], d["threshold"])


def fit_risk_model(rows: list[dict], labels: list[int], C: float = 1.0) -> RiskModel:
    from sklearn.linear_model import LogisticRegression
    names = sorted(rows[0])
    X = np.array([[r[n] for n in names] for r in rows], float)
    mean, scale = X.mean(0), X.std(0)
    scale[scale == 0] = 1.0
    lr = LogisticRegression(alpha=1 / C, max_iter=2000, class_weight=None).fit((X - mean) / scale, labels)
    return RiskModel(names, mean, scale, lr.coef_[0], float(lr.intercept_[0]))


def gates(fe: FieldEvidence, doc: DocumentEvidence, min_support: int = 2) -> list[str]:
    """Reasons that forbid ACCEPT regardless of the risk score."""
    r = []
    a = fe.agreement
    if fe.candidate_from_best_guess:
        r.append("candidate_is_only_a_best_guess")
    if a.get("distinct_values", 0) > 1:
        r.append("reads_disagree")
    if a.get("n_abstained", 0) and not fe.candidate_from_best_guess:
        r.append("some_read_abstained:" + ",".join(a.get("abstain_reasons", [])))
    if a.get("n_null", 0) and a.get("n_asserted", 0):
        r.append("some_read_found_nothing")
    if a.get("support", 0) < min_support:
        r.append("fewer_than_two_independent_reads")
    for c in fe.checks:
        if c.passed is False and "(supporting)" not in c.name:
            r.append(f"check_failed:{c.name}")
    if doc.doc_type.get("is_tax_invoice") is False:
        r.append("document_is_not_a_tax_invoice")
    if doc.instructions_found and a.get("support", 0) < 3:
        r.append("instructions_on_page_require_three_agreeing_reads")
    return r


def decide_field(fe: FieldEvidence, doc: DocumentEvidence, model: RiskModel | None,
                 min_support: int = 2) -> None:
    summarise_agreement(fe) if not fe.agreement else None
    fe.features = features(fe, doc)
    a = fe.agreement
    if fe.candidate is None:
        fe.status = ABSTAIN if a.get("n_asserted", 0) == 0 else REVIEW
        fe.reasons = ["no_read_produced_a_value:" + ",".join(a.get("abstain_reasons", []) or ["absent"])]
        return
    g = gates(fe, doc, min_support)
    if model is not None:
        fe.risk, fe.risk_explanation = model.score(fe.features)
    if g:
        fe.status, fe.reasons = REVIEW, g
        return
    if model is None or model.threshold is None:
        fe.status, fe.reasons = REVIEW, ["risk_model_not_calibrated"]
        return
    if fe.risk <= model.threshold:
        fe.status, fe.reasons = ACCEPT, [f"risk {fe.risk:.4f} ≤ τ {model.threshold:.4f}", "all_gates_passed"]
    else:
        fe.status, fe.reasons = REVIEW, [f"risk {fe.risk:.4f} > τ {model.threshold:.4f}"]


def decide_document(doc: DocumentEvidence, model: RiskModel | None,
                    min_support: int = 2) -> DocumentEvidence:
    for fe in doc.fields.values():
        decide_field(fe, doc, model, min_support)
    return doc
