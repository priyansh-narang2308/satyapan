"""CORD receipt benchmark: amounts, arithmetic, labels, and a full read-to-score run with a labelled TEST DOUBLE.
No number here says anything about Patram."""
import importlib.util
import json
from decimal import Decimal as D
from pathlib import Path

import cv2
import numpy as np
import pytest

from satyapan.decide.evidence import RECEIPT_FIELDS, DocumentEvidence
from satyapan.decide.policy import gates
from satyapan.evaluate.runner import Runner, sha
from satyapan.extract.parse import extract_json
from satyapan.pipeline import read_receipt, reparse
from satyapan.validate.receipts import parse_receipt_amount
from test_pipeline_plumbing import R
from test_runner import DOUBLE, build

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("build_cord", ROOT / "scripts/build_cord.py")
build_cord = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build_cord)


@pytest.mark.parametrize("text,want", [
    ("28.000", "28000"), ("28,000", "28000"), ("7 700", "7700"), ("Rp 28.000,00", "28000.00"), ("30000", "30000"),
    ("Rp 5272.73", "5272.73"), ("2,352,460", "2352460"), ("-9,545", "-9545"), ("Rp. 35.000", "35000"), ("0", "0"),
    ("", None), (None, None), ("Discount(0%)", "0"), ("28.000 or 29.000", None), ("no tax", None)])
def test_receipt_amounts(text, want):
    assert parse_receipt_amount(text) == (None if want is None else D(want))


def test_json_numbers_keep_their_dots():
    assert extract_json('{"a": 28.000}', numbers_as_text=True) == {"a": "28.000"}
    assert extract_json('{"a": 28.000}') == {"a": 28.0}


class Receipt:
    """Returns the given amounts for every read; a crop shows nothing."""
    provenance = DOUBLE

    def __init__(self, by_img):
        self.by_img = by_img

    def ask(self, images, prompt, prompt_id, max_tokens=None, image_ids=None):
        kv = self.by_img.get(sha(images[0]))
        if prompt_id.startswith("r0_quality"):
            return R('{"readable": true, "problems": []}')
        if prompt_id.startswith("r0_instr"):
            return R("NONE")
        assert "doctype" not in prompt_id and "words" not in prompt_id
        if prompt_id.startswith("r1"):
            return R(json.dumps(kv), [-0.01])
        v = kv and kv.get(prompt_id.split("_", 1)[1].rsplit("_", 1)[0])
        return R(v if v else "I don't know: not on the page.", [-0.01])


def png(i):
    return cv2.imencode(".png", np.random.default_rng(i).integers(0, 255, (60, 50, 3), np.uint8))[1].tobytes()


GOOD = {"receipt_total": "45.500", "receipt_subtotal": "41.364", "receipt_tax": "4.136", "service": None,
        "discount": None, "cash": "50.000", "change": "4.500"}


def read(kv):
    return read_receipt(Receipt({sha(png(1)): kv}), png(1), "r")


def test_consistent_receipt_passes_every_gate():
    d = read(GOOD)
    assert {f: d.fields[f].candidate for f in RECEIPT_FIELDS} == {
        "receipt_total": "45500.00", "receipt_subtotal": "41364.00", "receipt_tax": "4136.00"}
    assert not any(gates(d.fields[f], d) for f in RECEIPT_FIELDS)
    assert all(c.passed for c in d.fields["receipt_total"].checks)


@pytest.mark.parametrize("change", [{"receipt_total": "46.500"}, {"cash": "60.000"}])
def test_broken_arithmetic_blocks_the_total(change):
    d = read({**GOOD, **change})
    assert gates(d.fields["receipt_total"], d)


def test_tax_inclusive_service_and_discount_all_add_up():
    for kv in ({"receipt_total": "41.364"}, {"service": "2.000", "receipt_total": "47.500", "cash": None},
               {"discount": "-1.000", "receipt_total": "44.500", "cash": None}):
        d = read({**GOOD, "cash": None, **kv})
        assert not gates(d.fields["receipt_total"], d), kv


def test_reparse_gives_the_same_receipt():
    d = read(GOOD)
    again = reparse(DocumentEvidence.from_dict(json.loads(json.dumps(d.to_dict(), default=str))))
    assert again.to_dict() == d.to_dict()


def test_labels_become_expectations():
    gt = {"gt_parse": {"total": {"total_price": "45,500"}, "sub_total": {"tax_price": ["1", "2"]}}, "meta": {"image_id": 3}}
    r = build_cord.record("x", gt, "p", "s")
    assert r["expected"] == {"receipt_total": "ACCEPT", "receipt_subtotal": "ABSTAIN"}
    assert r["fields_left_out"] == ["receipt_tax"] and r["fields"] == ["receipt_total", "receipt_subtotal"]


def test_manifest_is_the_pinned_test_set():
    recs = [json.loads(l) for l in (ROOT / "data/manifests/cord_test.jsonl").read_text().splitlines()]
    assert len(recs) == 100 and all(r["domain"] == "receipt" for r in recs)
    for r in recs:
        assert set(r["fields"]) | set(r["fields_left_out"]) == set(RECEIPT_FIELDS)
        assert all((parse_receipt_amount(r["truth"][f]) is not None) == (r["expected"][f] == "ACCEPT") for f in r["fields"])


def test_frozen_gst_thresholds_score_receipts_end_to_end(tmp_path):
    run = Runner(tmp_path, expected_source=DOUBLE)
    run.read("calib", build(tmp_path, "calib", 310, 1))
    run.fit()
    before = (run.results / "frozen.json").read_bytes()
    label = {"total": {"total_price": "45,500"}, "sub_total": {"subtotal_price": "41,364", "tax_price": "4,136"}}
    cases = [(GOOD, label)] * 3 + [
        ({**GOOD, "receipt_total": "54.500", "cash": None}, label),                    # misread; the sum catches it
        ({**GOOD, "cash": None}, {**label, "total": {"total_price": "54,500"}}),       # wrong value, consistent sums
        (GOOD, {**label, "sub_total": {"subtotal_price": "41,364"}})]                  # tax is not labelled
    recs, seen = [], {}
    for i, (kv, gt) in enumerate(cases):
        img = png(i)
        (tmp_path / f"img/c{i}.png").write_bytes(img)
        recs.append(build_cord.record(f"c{i}", {"gt_parse": gt, "meta": {"image_id": i}}, f"img/c{i}.png", sha(img)))
        seen[sha(img)] = kv
    (tmp_path / "data/manifests/cord_test.jsonl").write_text("".join(json.dumps(r) + "\n" for r in recs))
    assert run.read("cord_test", Receipt(seen)) == 6
    rep = run.evaluate("cord_test")
    s = rep["systems"]["S"]
    assert s["n_fields"] == 18 and s["certified"] is None and rep["n_fields_left_out"] == 0
    rows = [json.loads(l) for l in (run.results / "cord_test/per_field.jsonl").read_text().splitlines()]
    ok = {(r["doc_id"], r["field"]): r for r in rows if r["system"] == "S"}
    assert ok["c0", "receipt_total"]["accepted"] and not ok["c0", "receipt_total"]["wrong_if_accepted"]
    assert not ok["c3", "receipt_total"]["eligible"]
    assert ok["c4", "receipt_total"]["accepted"] and ok["c4", "receipt_total"]["wrong_if_accepted"]
    assert s["wrong_accepted_by_expected"] == {"ABSTAIN": 1, "ACCEPT": 1}
    assert (run.results / "frozen.json").read_bytes() == before
