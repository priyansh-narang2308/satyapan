"""Selective-prediction statistics.

Protocol (docs/EVALUATION_PROTOCOL.md): the threshold is SELECTED on `calib` and CERTIFIED once on the
independent `certify` split. A guarantee is only ever stated from `certify`, never from the data used to choose it.

Units: fields inside one invoice are correlated, so
  - field-level rates get document-clustered bootstrap intervals;
  - the headline bound is DOCUMENT-level ("unsafe automation": a document with ≥1 wrongly accepted field),
    where documents are the independent units and the exact binomial (Clopper–Pearson) bound applies.
"""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass

import numpy as np
from scipy.stats import beta


def cp_upper(k: int, n: int, conf: float = 0.95) -> float:
    """One-sided Clopper–Pearson upper bound on a binomial rate."""
    if n == 0:
        return 1.0
    if k >= n:
        return 1.0
    return float(beta.ppf(conf, k + 1, n - k))


def cp_interval(k: int, n: int, conf: float = 0.95) -> tuple[float, float]:
    """Two-sided Clopper–Pearson interval."""
    if n == 0:
        return (0.0, 1.0)
    a = 1 - conf
    lo = 0.0 if k == 0 else float(beta.ppf(a / 2, k, n - k + 1))
    hi = 1.0 if k == n else float(beta.ppf(1 - a / 2, k + 1, n - k))
    return lo, hi


def n_required_zero_errors(risk: float = 0.01, conf: float = 0.95) -> int:
    """Smallest n such that 0 errors in n gives a one-sided upper bound ≤ risk (≈ 299 for 1% / 95%)."""
    return math.ceil(math.log(1 - conf) / math.log(1 - risk))


@dataclass
class RC:
    coverage: np.ndarray
    risk: np.ndarray
    thresholds: np.ndarray
    aurc: float
    e_aurc: float


def risk_coverage(risk_scores, wrong) -> RC:
    """Accept in order of increasing risk score. `wrong` = 1 if the (would-be accepted) answer is wrong.
    Ties are accepted together (no arbitrary tie-breaking)."""
    s = np.asarray(risk_scores, float)
    w = np.asarray(wrong, float)
    n = len(s)
    if n == 0:
        return RC(np.array([]), np.array([]), np.array([]), float("nan"), float("nan"))
    order = np.argsort(s, kind="stable")
    s, w = s[order], w[order]
    cum_w = np.cumsum(w)
    last = np.r_[np.nonzero(np.diff(s))[0], n - 1]  # last index of each tie group
    cov = (last + 1) / n
    rsk = cum_w[last] / (last + 1)
    # AURC: mean selective risk over every coverage level 1/n..1 (tie groups weighted by size)
    sizes = np.diff(np.r_[-1, last])
    aurc = float(np.sum(rsk * sizes) / n)
    p = w.mean()
    k_ok = int(round(n * (1 - p)))
    opt = np.array([0.0 if i < k_ok else (i + 1 - k_ok) / (i + 1) for i in range(n)])
    e_aurc = aurc - float(opt.mean())
    return RC(cov, rsk, s[last], aurc, e_aurc)


def select_threshold(risk_scores, wrong, alpha: float = 0.01, conf: float = 0.95) -> float | None:
    """On CALIBRATION data: the largest threshold τ (accept if score ≤ τ) whose accepted set has a
    Clopper–Pearson upper bound ≤ alpha. This is a selection rule, not a guarantee."""
    s = np.asarray(risk_scores, float)
    w = np.asarray(wrong, int)
    best = None
    for t in np.unique(s):
        m = s <= t
        if cp_upper(int(w[m].sum()), int(m.sum()), conf) <= alpha:
            best = float(t)
    return best


def select_threshold_docs(doc_ids, risk_scores, wrong, n_docs: int, alpha: float = 0.01,
                          conf: float = 0.95) -> float | None:
    """On CALIBRATION data: the largest τ whose DOCUMENT-level unsafe rate (≥1 wrong accepted field) has a
    Clopper–Pearson upper bound ≤ alpha over all n_docs. This is the quantity `certify` later tests. A field-level
    rule would allow several times more unsafe documents than the certificate permits."""
    s = np.asarray(risk_scores, float)
    if len(s) == 0:
        return None
    first_bad: dict = {}   # the score at which each document becomes unsafe
    for d, x, w in zip(doc_ids, s, wrong):
        if w:
            first_bad[d] = min(x, first_bad.get(d, np.inf))
    bad = np.array(sorted(first_bad.values()))
    ok = [t for t in np.unique(s) if cp_upper(int((bad <= t).sum()), n_docs, conf) <= alpha]
    return float(max(ok)) if ok else None


def cluster_bootstrap(groups, numer, denom, n_boot: int = 2000, seed: int = 0, conf: float = 0.95):
    """CI for sum(numer)/sum(denom) resampling whole documents (clusters)."""
    by = defaultdict(lambda: [0.0, 0.0])
    for g, a, b in zip(groups, numer, denom):
        by[g][0] += a
        by[g][1] += b
    arr = np.array(list(by.values()))
    if len(arr) == 0 or arr[:, 1].sum() == 0:
        return float("nan"), (float("nan"), float("nan"))
    point = arr[:, 0].sum() / arr[:, 1].sum()
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(arr), size=(n_boot, len(arr)))
    num = arr[idx, 0].sum(1)
    den = arr[idx, 1].sum(1)
    vals = np.where(den > 0, num / np.maximum(den, 1e-12), np.nan)
    a = (1 - conf) / 2
    return float(point), (float(np.nanquantile(vals, a)), float(np.nanquantile(vals, 1 - a)))


def paired_difference(doc_ids, acc_a, wrong_a, acc_b, wrong_b, n_boot: int = 2000, seed: int = 0) -> dict:
    """System A minus system B on the same documents (paired document bootstrap): coverage and selective risk."""
    ids = {d: i for i, d in enumerate(dict.fromkeys(doc_ids))}
    m = np.zeros((len(ids), 5))
    for d, aa, wa, ab, wb in zip(doc_ids, acc_a, wrong_a, acc_b, wrong_b):
        m[ids[d]] += [1, aa, aa and wa, ab, ab and wb]

    def diff(t):
        with np.errstate(invalid="ignore", divide="ignore"):
            cov = (t[..., 1] - t[..., 3]) / t[..., 0]
            risk = t[..., 2] / t[..., 1] - t[..., 4] / t[..., 3]
        return cov, risk
    idx = np.random.default_rng(seed).integers(0, len(m), size=(n_boot, len(m)))
    boot = diff(m[idx].sum(1))
    out = {}
    for name, point, b in zip(("coverage_diff", "risk_diff"), diff(m.sum(0)), boot):
        b = b[np.isfinite(b)]
        out[name] = float(point) if np.isfinite(point) else None
        out[name + "_ci95"] = [float(x) for x in np.quantile(b, [0.025, 0.975])] if len(b) else None
    return out


def certify(doc_ids, accepted, wrong, risk: float = 0.01, conf: float = 0.95) -> dict:
    """Certification report on an independent split with a FROZEN threshold.
    accepted/wrong are per-field booleans; doc_ids group fields into documents."""
    docs = defaultdict(lambda: {"accepted": 0, "unsafe": False})
    for d, a, w in zip(doc_ids, accepted, wrong):
        docs[d]["accepted"] += int(a)
        docs[d]["unsafe"] |= bool(a and w)
    n_docs = len(docs)
    n_docs_with_accept = sum(1 for v in docs.values() if v["accepted"])
    k_unsafe = sum(1 for v in docs.values() if v["unsafe"])
    n_acc = int(sum(accepted))
    k_wrong = int(sum(1 for a, w in zip(accepted, wrong) if a and w))
    field_risk, field_ci = cluster_bootstrap(doc_ids, [int(a and w) for a, w in zip(accepted, wrong)],
                                             [int(a) for a in accepted])
    cov, cov_ci = cluster_bootstrap(doc_ids, [int(a) for a in accepted], [1] * len(accepted))
    return {
        "n_docs": n_docs, "n_fields": len(accepted), "n_accepted_fields": n_acc, "n_wrong_accepted_fields": k_wrong,
        "field_coverage": cov, "field_coverage_ci95_cluster": cov_ci,
        "field_selective_risk": field_risk, "field_selective_risk_ci95_cluster": field_ci,
        "unsafe_docs": k_unsafe, "docs_with_any_accept": n_docs_with_accept,
        "unsafe_doc_rate": k_unsafe / n_docs if n_docs else float("nan"),
        "unsafe_doc_rate_cp_upper95": cp_upper(k_unsafe, n_docs, conf),
        "target_risk": risk, "certified": cp_upper(k_unsafe, n_docs, conf) <= risk,
        "docs_needed_if_zero_unsafe": n_required_zero_errors(risk, conf),
    }
