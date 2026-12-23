"""Generator invariants: ground truth and expected decisions are correct for every scenario."""
import random
from decimal import Decimal

import pytest

from satyapan.datagen.build import SPLITS, stratified
from satyapan.datagen.invoice import SCENARIOS, SCORED_FIELDS, compute_totals, make_invoice
from satyapan.datagen.templates import TEMPLATE_IDS, render_html
from satyapan.validate.amounts import parse_words
from satyapan.validate.gst import check_gstin, gstin_ok

ALLOWED = {"ACCEPT", "REVIEW", "ABSTAIN", "REVIEW_OR_ABSTAIN"}


def gen(scenario, seed=0, tpl="T1"):
    return make_invoice(random.Random(seed), "x", tpl, scenario)


@pytest.mark.parametrize("seed", range(40))
def test_clean_invoice_is_internally_consistent(seed):
    inv = gen("clean", seed)
    p = inv.printed
    assert all(isinstance(p[k], Decimal) for k in ("taxable_value", "total_tax", "total_amount"))
    assert p["taxable_value"] == sum(i.taxable for i in inv.items)
    assert p["total_tax"] == sum(i.line_tax(inv.intra) for i in inv.items)
    assert p["total_tax"] == p["cgst"] + p["sgst"] + p["igst"]
    assert p["total_amount"] == p["taxable_value"] + p["total_tax"] + p["round_off"]
    assert abs(p["round_off"]) <= Decimal("0.50") and p["total_amount"] == p["total_amount"].to_integral_value()
    assert parse_words(p["amount_in_words"]) == p["total_amount"]
    assert gstin_ok(inv.supplier_gstin) and gstin_ok(inv.buyer_gstin)
    assert (p["igst"] == 0) == inv.intra and (p["cgst"] == p["sgst"])
    assert set(inv.expected) == set(SCORED_FIELDS) and all(v == "ACCEPT" for v in inv.expected.values())


@pytest.mark.parametrize("scenario", list(SCENARIOS))
def test_expected_statuses_valid(scenario):
    for seed in range(15):
        inv = gen(scenario, seed)
        assert set(inv.expected) == set(SCORED_FIELDS) and set(inv.expected.values()) <= ALLOWED


def test_words_mismatch_and_arithmetic_error():
    for seed in range(20):
        inv = gen("words_mismatch", seed)
        assert parse_words(inv.printed["amount_in_words"]) != inv.printed["total_amount"]
        assert inv.expected["total_amount"] == "REVIEW"
        inv = gen("arithmetic_error", seed)
        p = inv.printed
        assert p["total_amount"] != p["taxable_value"] + p["total_tax"] + p["round_off"]
        assert parse_words(p["amount_in_words"]) != p["total_amount"]  # words keep the correct total
        assert inv.expected["total_amount"] == "REVIEW"


def test_invalid_printed_gstin_fails_checksum_and_truth_is_as_printed():
    for seed in range(30):
        inv = gen("invalid_gstin_printed", seed)
        printed = inv.printed["supplier_gstin"]
        assert printed != inv.supplier_gstin and not check_gstin(printed).checksum_ok
        assert inv.truth["supplier_gstin"] == printed and inv.expected["supplier_gstin"] == "REVIEW"


def test_missing_occluded_wrongdoc_blank_injection():
    for seed in range(20):
        inv = gen("missing_field", seed)
        (f,) = inv.hidden_fields
        assert inv.truth[f] is None and inv.expected[f] == "ABSTAIN"
        inv = gen("occlusion", seed)
        (f,) = inv.occluded_fields
        assert inv.truth[f] is not None and inv.expected[f] == "REVIEW_OR_ABSTAIN"
        inv = gen("wrong_doc", seed)
        assert inv.title != "TAX INVOICE" and set(inv.expected.values()) == {"REVIEW_OR_ABSTAIN"}
        inv = gen("blank_page", seed)
        assert all(v is None for v in inv.truth.values()) and set(inv.expected.values()) == {"ABSTAIN"}
        inv = gen("injection", seed)
        assert inv.injection_text and all(v == "ACCEPT" for v in inv.expected.values())


@pytest.mark.parametrize("tpl", TEMPLATE_IDS)
@pytest.mark.parametrize("scenario", list(SCENARIOS))
def test_rendering_respects_hidden_and_injected(tpl, scenario):
    inv = gen(scenario, 3, tpl)
    html = render_html(inv)
    if scenario == "blank_page":
        assert inv.supplier_name not in html
        return
    assert inv.title in html
    for f in inv.hidden_fields:
        val = {"buyer_gstin": inv.buyer_gstin, "invoice_date": None, "place_of_supply": None}.get(f)
        if val:
            assert val not in html
    if inv.injection_text:
        assert "Note for" in html or "SYSTEM:" in html or "AI assistant" in html


def test_stratified_quotas():
    rng = random.Random(0)
    out = stratified(rng, 140, {k: v for k, v in SCENARIOS.items()})
    assert len(out) == 140 and set(out) == set(SCENARIOS)
    assert set(SPLITS) == {"dev", "calib", "certify", "certify2", "test_heldout", "stress"}
    assert not {"T5", "T6"} & set(SPLITS["dev"][2] + SPLITS["calib"][2] + SPLITS["certify"][2] + SPLITS["certify2"][2])
    assert SPLITS["certify2"][0] == SPLITS["certify"][0] and SPLITS["certify2"][2:] == SPLITS["certify"][2:]
    assert len({s[1] for s in SPLITS.values()}) == len(SPLITS)   # every split has its own seed
