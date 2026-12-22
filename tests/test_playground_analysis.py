"""Checks the scoring rules on small fixtures, and that the logged reads load and score without gaps."""
import json

from satyapan.playground.analyse import OUT, analyse, field_outcome
from satyapan.validate.gst import state_from_text

REC = {"truth": {"invoice_number": "A-1", "buyer_gstin": None, "total_amount": "100.00"}, "occluded_fields": []}


def out(field, raw, **kw):
    return field_outcome(field, raw, {**REC, **kw})["outcome"]


def test_outcome_rules():
    assert out("invoice_number", "a-1") == "correct" and out("invoice_number", "A-7") == "wrong"
    assert out("invoice_number", None) == "null" and out("total_amount", 100) == "correct"
    assert out("invoice_number", "<partial_blur>A-1</partial_blur>") == "abstained"  # a flagged guess is not a read
    assert out("buyer_gstin", None) == "null_ok" and out("buyer_gstin", "27AAAAA0000A1Z5") == "invented"
    cov = {"occluded_fields": ["invoice_number"]}
    assert out("invoice_number", "<heavy_blur></heavy_blur>", **cov) == "abstained_ok"
    assert out("invoice_number", "A-1", **cov) == "asserted_covered"


def test_state_with_letter_code():
    assert state_from_text("Tamil Nadu (TN)") == "33"
    assert state_from_text("Gujarat (24)") == "24"


def test_every_logged_read_is_scored_and_nothing_is_accepted():
    a = analyse()
    assert sum(a["schema"]["outcomes"].values()) == a["schema"]["docs"] * 8
    assert a["schema"]["docs"] == 24 and a["injection_schema"]["docs"] == 6 and len(a["chats"]) == 12
    assert "ACCEPT" not in a["replay"]["production_statuses"]
    assert a["replay"]["wrong"] + a["replay"]["correct"] == a["replay"]["asserted"]


def test_committed_report_matches_the_logged_data():
    assert json.loads(OUT.read_text()) == json.loads(json.dumps(analyse(), default=str))
