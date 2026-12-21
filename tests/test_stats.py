import numpy as np
from satyapan.evaluate.stats import (certify, cluster_bootstrap, cp_interval, cp_upper, n_required_zero_errors,
                                     risk_coverage, select_threshold)


def test_zero_error_sample_size():
    assert n_required_zero_errors(0.01, 0.95) == 299
    assert cp_upper(0, 299) <= 0.01 < cp_upper(0, 298)


def test_cp_known_values():
    lo, hi = cp_interval(0, 10)
    assert lo == 0 and abs(hi - 0.3085) < 1e-3          # standard table value
    assert abs(cp_upper(0, 10) - (1 - 0.05 ** 0.1)) < 1e-9  # closed form for k=0


def test_risk_coverage_perfect_ranker_has_zero_eaurc():
    s = np.arange(10); w = np.array([0] * 8 + [1, 1])
    rc = risk_coverage(s, w)
    assert abs(rc.e_aurc) < 1e-12 and rc.coverage[-1] == 1 and abs(rc.risk[-1] - 0.2) < 1e-12


def test_ties_accepted_together():
    rc = risk_coverage([0, 0, 1], [0, 1, 0])
    assert list(rc.coverage) == [2 / 3, 1.0]


def test_select_threshold_is_conservative():
    rng = np.random.default_rng(0)
    s = rng.random(3000); w = (rng.random(3000) < s * 0.05).astype(int)
    t = select_threshold(s, w, alpha=0.01)
    m = s <= t
    assert cp_upper(int(w[m].sum()), int(m.sum())) <= 0.01


def test_cluster_bootstrap_and_certify():
    docs = [d for d in range(300) for _ in range(8)]
    acc = [True] * len(docs); wrong = [False] * len(docs)
    rep = certify(docs, acc, wrong)
    assert rep["unsafe_docs"] == 0 and rep["certified"] and rep["n_docs"] == 300
    wrong[0] = True
    rep = certify(docs, acc, wrong)
    assert rep["unsafe_docs"] == 1 and not rep["certified"]
    p, (lo, hi) = cluster_bootstrap(docs, [int(w) for w in wrong], [1] * len(docs))
    assert lo <= p <= hi
