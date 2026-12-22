import copy
import json
import random

import pytest

from satyapan.datagen.invoice import SCENARIOS, make_invoice, manifest_record
from satyapan.datagen.verify import truth_errors


def rec(sc, seed=3):
    return json.loads(json.dumps(manifest_record(make_invoice(random.Random(seed), "x", "T1", sc)), default=str))


@pytest.mark.parametrize("sc", list(SCENARIOS))
def test_generated_truth_passes(sc):
    assert all(truth_errors(rec(sc, s)) == [] for s in range(30))


@pytest.mark.parametrize("field,value,problem", [
    ("total_amount", "1.00", "printed total"), ("taxable_value", "1.00", "taxable value"),
    ("buyer_gstin", "27AAAAA0000A1Z9", "buyer GSTIN checksum"), ("invoice_date", None, "missing value")])
def test_wrong_truth_is_caught(field, value, problem):
    r = copy.deepcopy(rec("clean"))
    r["truth"][field] = value
    assert problem in truth_errors(r)
    r = rec("words_mismatch")
    r["expected"]["total_amount"] = "ACCEPT"
    assert truth_errors(r) == ["expected status"]
