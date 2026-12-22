"""Plumbing test with a STUB client (a test double that returns fixed strings). It checks that the pipeline wires
prompts → parser → evidence → checks → decision. It says nothing about Patram's real behaviour."""
import json
import random
from dataclasses import dataclass

import cv2
import numpy as np

from satyapan.datagen.invoice import make_invoice
from satyapan.decide.policy import ABSTAIN, REVIEW
from satyapan.patram import prompts as P
from satyapan.pipeline import read_document


@dataclass
class R:
    text: str
    token_logprobs: list | None = None
    tokens: list | None = None
    latency_s: float = 0.0
    cached: bool = True
    key: str = "stub"


class Stub:
    def __init__(self, inv, hide=()):
        t, p = inv.truth, inv.printed
        self.kv = {k: (None if k in hide else str(v)) for k, v in t.items()}
        self.kv.update(cgst=str(p["cgst"]), sgst=str(p["sgst"]), igst=str(p["igst"]), amount_in_words=p["amount_in_words"],
                       line_items=[{"amount": str(i.taxable)} for i in inv.items])
        self.words, self.hide, self.calls = p["amount_in_words"], set(hide), []

    def ask(self, images, prompt, prompt_id, max_tokens=None, image_ids=None):
        self.calls.append(prompt_id)
        if prompt_id.startswith("r0_doctype"):
            return R('{"title": "TAX INVOICE", "is_tax_invoice": true}')
        if prompt_id.startswith("r0_quality"):
            return R('{"readable": true, "problems": []}')
        if prompt_id.startswith("r0_instr"):
            return R("NONE")
        if prompt_id.startswith("r1"):
            return R(json.dumps(self.kv))
        f = prompt_id.split("_", 1)[1].rsplit("_", 1)[0]
        if f == "amount_in_words":
            return R(self.words)
        if f in self.hide:
            return R("I don't know: the field is not on the page.")
        return R(str(self.kv[f]))


def img():
    return cv2.imencode(".png", np.full((200, 160, 3), 255, np.uint8))[1].tobytes()


def test_pipeline_wires_everything_and_never_accepts_uncalibrated():
    inv = make_invoice(random.Random(1), "p", "T1", "clean")
    stub = Stub(inv)
    doc = read_document(stub, img(), "p", model=None)
    assert {P.PROMPT_IDS["R0_doctype"], P.PROMPT_IDS["R1"]} <= set(stub.calls)
    fe = doc.fields["total_amount"]
    assert fe.agreement["support"] == 2 and fe.status == REVIEW and fe.reasons == ["risk_model_not_calibrated"]
    assert all(c.passed is not False for c in fe.checks), [c for c in fe.checks]


def test_pipeline_abstains_on_missing_field():
    inv = make_invoice(random.Random(2), "p", "T1", "clean")
    doc = read_document(Stub(inv, hide=["buyer_gstin"]), img(), "p", model=None)
    assert doc.fields["buyer_gstin"].status == ABSTAIN


def test_mismatching_words_read_is_not_hidden_by_a_matching_one():
    from decimal import Decimal as D
    from satyapan.pipeline import pick_words
    assert pick_words([D("100"), D("90")], "100.00") == D("90")
    assert pick_words([D("100"), D("100")], "100.00") == D("100")
    assert pick_words([], "100.00") is None


def test_evidence_round_trips_through_json():
    from satyapan.decide.evidence import DocumentEvidence
    inv = make_invoice(random.Random(3), "p", "T1", "clean")
    doc = read_document(Stub(inv), img(), "p", model=None)
    d = json.loads(json.dumps(doc.to_dict()))
    assert DocumentEvidence.from_dict(d).to_dict() == doc.to_dict()


def test_blur_tag_never_becomes_a_candidate_value():
    inv = make_invoice(random.Random(4), "p", "T1", "clean")
    stub = Stub(inv)
    stub.kv["invoice_number"] = "<heavy_blur>445/25-26?</heavy_blur>"
    fe = read_document(stub, img(), "p", model=None).fields["invoice_number"]
    assert fe.candidate_from_best_guess and fe.candidate == "445/25-26"
    assert "candidate_is_only_a_best_guess" in fe.reasons


class HalfStub(Stub):
    """The schema read gives a wrong buyer GSTIN, so the enlarged halves are read too, with the answers given."""
    def __init__(self, inv, top, bottom):
        super().__init__(inv)
        self.halves, self.ids = {"top": top, "bottom": bottom}, []

    def ask(self, images, prompt, prompt_id, max_tokens=None, image_ids=None):
        if prompt_id.startswith("r3_"):
            self.ids += image_ids
            return R(self.halves["top" if "top" in image_ids[0] else "bottom"])
        return super().ask(images, prompt, prompt_id, max_tokens)


ABSENT = "I don't know. The page does not show a grand total."


def test_a_half_without_the_field_is_ignored_unless_both_halves_lack_it():
    from satyapan.pipeline import reparse
    inv = make_invoice(random.Random(5), "p", "T1", "clean")
    total = str(inv.truth["total_amount"])
    for bottom, abstained in ((total, 0), (ABSENT, 2), ("I don't know. It is too blurred.", 1)):
        stub = HalfStub(inv, ABSENT, bottom)
        stub.words = "Rupees One Only"           # fails the words check, which triggers the enlarged reads
        doc = read_document(stub, img(), "p", model=None)
        assert doc.fields["total_amount"].agreement["n_abstained"] == abstained
        assert stub.ids[0] == f"{doc.sha256}:top_half_2x"
        assert reparse(type(doc).from_dict(json.loads(json.dumps(doc.to_dict())))).to_dict() == doc.to_dict()
