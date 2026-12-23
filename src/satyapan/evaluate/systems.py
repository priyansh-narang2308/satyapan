"""Satyapan, the baselines B0–B3 and the ablations, all computed from the SAME stored evidence (no model calls).

Each system maps a field to (eligible, value, score). It accepts when eligible and score ≤ its frozen τ.
Systems without a score (B0, B1, B3, S) need no τ. `S` follows the rules of 23 Dec; `S_registered` is the original
risk-model policy. The `_checked` baselines are limited to the fields S may accept, for a like-for-like comparison. See docs/EVALUATION_PROTOCOL.md."""
from __future__ import annotations

import copy
from dataclasses import dataclass

import numpy as np

from satyapan.datagen.invoice import SCORED_FIELDS
from satyapan.decide.evidence import DocumentEvidence, FieldEvidence
from satyapan.decide.policy import RULES, RiskModel, features, fit_risk_model, gates, rule_gates
from satyapan.evaluate.stats import select_threshold_docs
from satyapan.pipeline import derive

SCHEMA, TARGETED, CROP = "kv_schema", "ocr3_targeted", "ocr3_crop"


@dataclass
class Row:
    doc_id: str
    field: str
    eligible: bool
    value: str | None
    score: float | None   # None = the system cannot score this field
    wrong: bool           # accepting this value would be an unsafe acceptance (protocol definition)
    feats: dict | None = None
    accepted: bool = False


def fields_of(rec: dict) -> list[str]:
    """The fields scored on this document. Receipts list their own."""
    return rec.get("fields", SCORED_FIELDS)


def is_wrong(field: str, value, rec: dict) -> bool:
    """Unsafe if accepted: value ≠ truth, or the field's expected status is not ACCEPT."""
    from satyapan.decide.evidence import normalise
    return rec["expected"][field] != "ACCEPT" or value is None or value != normalise(field, rec["truth"][field])


def _obs(fe: FieldEvidence, op: str):
    return next((o for o in fe.observations if o.operation == op), None)


# ---- baselines: (eligible, value, score) from one FieldEvidence ----
def b0(fe):
    """Raw Patram: any non-empty schema value, including a guess it flagged. An empty tag is not a value."""
    o = _obs(fe, SCHEMA)
    v = None if o is None else o.normalised or o.best_guess
    return v is not None, v, 0.0


def b1(fe):
    o = _obs(fe, SCHEMA)
    ok = o is not None and o.asserts_value
    return ok, o.normalised if ok else None, 0.0


def b2(fe):
    ok, v, _ = b1(fe)
    lp = _obs(fe, SCHEMA).logprob_mean if ok else None
    return ok, v, None if lp is None else -lp


def b3(fe):
    a, b = _obs(fe, SCHEMA), _obs(fe, TARGETED)
    ok = bool(a and b and a.asserts_value and b.asserts_value and a.normalised == b.normalised)
    return ok, a.normalised if ok else None, 0.0


BASELINES = {"B0": b0, "B1": b1, "B2": b2, "B3": b3}
CHECKED_ONLY = {f"{n}_checked": BASELINES[n] for n in ("B0", "B1", "B3")}


# ---- Satyapan and its ablations ----
@dataclass(frozen=True)
class Variant:
    drop_ops: tuple[str, ...] = ()
    checks: bool = True
    probes: bool = True
    rules: bool = True
    min_support: int = 2


VARIANTS = {
    "S": Variant(),
    "S_no_checks": Variant(checks=False),
    "S_no_targeted": Variant(drop_ops=(TARGETED, CROP), min_support=1),  # one read left, so agreement is impossible
    "S_no_crops": Variant(drop_ops=(CROP,)),
    "S_no_probes": Variant(probes=False),
    "S_registered": Variant(rules=False),
}


def view(doc: DocumentEvidence, var: Variant) -> DocumentEvidence:
    """The evidence this variant would have seen, with agreement and checks recomputed."""
    d = copy.deepcopy(doc)
    q = d.quality
    if not var.probes:
        d.doc_type, d.instructions_found = {}, []
        q.pop("patram_problems", None)
    for fe in d.fields.values():
        fe.observations = [o for o in fe.observations if o.operation not in var.drop_ops]
    derive(d, checks=var.checks)
    return d


def satyapan_rows(docs, recs, var: Variant) -> list[Row]:
    rows = []
    for doc in docs:
        d = view(doc, var)
        for f in fields_of(recs[doc.doc_id]):
            fe = d.field(f)
            feats = features(fe, d)
            ok = fe.candidate is not None and not (rule_gates if var.rules else gates)(fe, d, var.min_support)
            rows.append(Row(doc.doc_id, f, ok, fe.candidate, None, is_wrong(f, fe.candidate, recs[doc.doc_id]), feats))
    return rows


def baseline_rows(docs, recs, fn) -> list[Row]:
    rows = []
    for doc in docs:
        for f in fields_of(recs[doc.doc_id]):
            ok, v, s = fn(doc.field(f))
            rows.append(Row(doc.doc_id, f, ok, v, s, is_wrong(f, v, recs[doc.doc_id])))
    return rows


def fit(docs, recs, alpha: float = 0.01, folds: int = 5) -> dict:
    """Fit on `calib` only. τ is selected on out-of-fold scores (folds split by document), so the risk model is
    never judged on documents it was fitted to. The final model then uses all of `calib`."""
    from sklearn.model_selection import GroupKFold
    frozen = {}
    for name, var in VARIANTS.items():
        if var.rules:
            rows = [r for r in satyapan_rows(docs, recs, var) if r.eligible]
            frozen[name] = {"rules": RULES, "model": None, "threshold": None, "n_fit": len(rows),
                            "n_wrong": sum(r.wrong for r in rows)}
            continue
        # Fit where a decision is really made: fields that pass every gate.
        rows = [r for r in satyapan_rows(docs, recs, var) if r.eligible]
        y = np.array([int(r.wrong) for r in rows])
        groups = [r.doc_id for r in rows]
        if len(set(y)) < 2 or len(set(groups)) < folds:
            frozen[name] = {"model": None, "threshold": None, "n_fit": len(rows), "n_wrong": int(y.sum()),
                            "why": "calibration needs both correct and wrong gated fields in enough documents"}
            continue
        oof = np.full(len(rows), np.nan)
        for tr, te in GroupKFold(folds).split(rows, y, groups):
            if len(set(y[tr])) < 2:
                continue
            m = fit_risk_model([rows[i].feats for i in tr], y[tr].tolist())
            oof[te] = [m.score(rows[i].feats)[0] for i in te]
        ok = np.isfinite(oof)
        m = fit_risk_model([r.feats for r in rows], y.tolist())
        frozen[name] = {"model": {"names": m.names, "mean": m.mean.tolist(), "scale": m.scale.tolist(),
                                  "coef": m.coef.tolist(), "intercept": m.intercept},
                        "threshold": select_threshold_docs([g for g, k in zip(groups, ok) if k], oof[ok], y[ok],
                                                           len(docs), alpha),
                        "n_fit": len(rows), "n_wrong": int(y.sum())}
    rows = [r for r in baseline_rows(docs, recs, b2) if r.eligible and r.score is not None]
    frozen["B2"] = {"threshold": select_threshold_docs([r.doc_id for r in rows], [r.score for r in rows],
                                                        [r.wrong for r in rows], len(docs), alpha), "n_fit": len(rows), "n_wrong": sum(r.wrong for r in rows)}
    return frozen


def apply(docs, recs, frozen: dict) -> dict[str, list[Row]]:
    out = {}
    for name, fn in BASELINES.items():
        rows = baseline_rows(docs, recs, fn)
        tau = frozen["B2"]["threshold"] if name == "B2" else 0.0
        for r in rows:
            r.accepted = bool(r.eligible and tau is not None and r.score is not None and r.score <= tau)
        out[name] = rows
    for name, fn in CHECKED_ONLY.items():
        rows = baseline_rows(docs, recs, fn)
        for r in rows:
            r.accepted = bool(r.eligible and r.field in RULES["auto_fields"])
        out[name] = rows
    for name, var in VARIANTS.items():
        rows, fz = satyapan_rows(docs, recs, var), frozen[name]
        if var.rules:
            for r in rows:
                r.accepted = r.eligible
        elif fz["model"]:
            m = RiskModel(fz["model"]["names"], *(np.array(fz["model"][k]) for k in ("mean", "scale", "coef")),
                          fz["model"]["intercept"], fz["threshold"])
            for r in rows:
                r.score = m.score(r.feats)[0]
                r.accepted = bool(r.eligible and fz["threshold"] is not None and r.score <= fz["threshold"])
        out[name] = rows
    return out
