"""Read pipeline: Patram reads → evidence graph → checks → decision.

Read channels (each one Patram call, cached):
  R0  document probes: classification, OCR 3.0 image-quality report, OCR 3.0 instruction transcription
  R1  key-value extraction against our schema (JSON)            → observations for every field
  R1b element parsing of the line-item table (JSON)             → Σ line amounts for a check
  R2  OCR 3.0 targeted read per scored field + amount in words  → independent observations
  R3  adaptive re-read: only for fields still gated after R1+R2, on 2× upscaled halves of the page

STATUS: ran on the open weights in the 20-document pilot (22 Dec 2026). No calibrated result exists yet.
"""
from __future__ import annotations

import hashlib
import io
from decimal import Decimal

import cv2
import numpy as np

from satyapan.datagen.invoice import SCORED_FIELDS
from satyapan.decide.checks import run_checks, run_receipt_checks
from satyapan.decide.evidence import RECEIPT_FIELDS, DocumentEvidence, Observation, normalise, summarise_document
from satyapan.decide.policy import RiskModel, decide_document, gates
from satyapan.extract.parse import extract_json, parse_abstention
from satyapan.patram import prompts as P
from satyapan.patram import receipt_prompts as RP
from satyapan.validate.amounts import parse_figure, parse_words
from satyapan.validate.receipts import parse_receipt_amount

EXTRA_FIELDS = ["cgst", "sgst", "igst"]


def _lp(resp):
    lps = resp.token_logprobs or []
    return (float(np.mean(lps)), float(np.min(lps))) if lps else (None, None)


def image_quality(img_bytes: bytes) -> dict:
    arr = cv2.imdecode(np.frombuffer(img_bytes, np.uint8), cv2.IMREAD_GRAYSCALE)
    lap = float(cv2.Laplacian(arr, cv2.CV_64F).var())
    edges = cv2.Canny(arr, 50, 150)
    lines = cv2.HoughLines(edges, 1, np.pi / 360, 300)
    skew = 0.0
    if lines is not None:
        angs = [np.degrees(t) - 90 for _, t in lines[:50, 0] if abs(np.degrees(t) - 90) < 20]
        skew = float(np.median(angs)) if angs else 0.0
    return {"laplacian_var": lap, "skew_deg": skew, "height": int(arr.shape[0]), "width": int(arr.shape[1])}


def halves_2x(img_bytes: bytes) -> list[tuple[str, bytes]]:
    arr = cv2.imdecode(np.frombuffer(img_bytes, np.uint8), cv2.IMREAD_COLOR)
    h = arr.shape[0]
    out = []
    for name, (a, b) in {"top": (0, int(h * 0.6)), "bottom": (int(h * 0.4), h)}.items():
        crop = cv2.resize(arr[a:b], None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
        out.append((name, cv2.imencode(".png", crop)[1].tobytes()))
    return out


def _obs(field, op, pid, raw, resp, region=None) -> Observation:
    rd = parse_abstention(raw)
    mean, mn = _lp(resp)
    return Observation(field=field, operation=op, prompt_id=pid, raw=None if raw is None else str(raw),
                       normalised=normalise(field, rd.value) if not rd.abstained else None,
                       abstained=rd.abstained, abstain_reason=rd.reason,
                       best_guess=normalise(field, rd.best_guess) if rd.best_guess else None,
                       region=region, logprob_mean=mean, logprob_min=mn, response_key=resp.key)


def _words(raw) -> Decimal | None:
    rd = parse_abstention(None if raw is None else str(raw))
    return None if rd.abstained or rd.value is None else parse_words(rd.value)


def pick_words(reads: list[Decimal], total: str | None) -> Decimal | None:
    """When two reads of the amount in words differ, keep one that contradicts the figures. Patram can rewrite the
    printed words to match the figures (Playground, dev-0059), so a matching read must not hide a mismatching one."""
    if not reads:
        return None
    return next((w for w in reads if total is not None and str(w.quantize(Decimal("0.01"))) != total), reads[0])


def read_document(client, img_bytes: bytes, doc_id: str, model: RiskModel | None = None,
                  adaptive: bool = True) -> DocumentEvidence:
    doc = DocumentEvidence(doc_id=doc_id, sha256=hashlib.sha256(img_bytes).hexdigest())
    imgs = [img_bytes]
    doc.quality = image_quality(img_bytes)

    # R0 probes
    r = client.ask(imgs, P.R0_DOCTYPE, P.PROMPT_IDS["R0_doctype"], max_tokens=128)
    j = extract_json(r.text) or {}
    doc.doc_type = {"title": j.get("title"), "is_tax_invoice": j.get("is_tax_invoice"), "raw": r.text}
    _page_probes(client, imgs, doc)

    # R1 schema extraction
    r1 = client.ask(imgs, P.R1_SCHEMA, P.PROMPT_IDS["R1"], max_tokens=2048)
    j = extract_json(r1.text)
    if not isinstance(j, dict):
        doc.flags.append("schema_extraction_unparseable")
        j = {}
    for f in SCORED_FIELDS + EXTRA_FIELDS:
        doc.field(f).observations.append(_obs(f, "kv_schema", P.PROMPT_IDS["R1"], j.get(f), r1))
    words_r1 = j.get("amount_in_words")
    items = j.get("line_items") if isinstance(j.get("line_items"), list) else []
    doc.line_items = items
    line_total = None
    try:
        amts = [parse_figure(it.get("amount")) for it in items if isinstance(it, dict)]
        if amts and all(a is not None for a in amts):
            line_total = sum(amts, Decimal("0"))
    except Exception:
        line_total = None

    # R2 OCR 3.0 targeted reads
    for f in SCORED_FIELDS:
        pid = f"r2_{f}_{P.VERSION}"
        r = client.ask(imgs, P.R2_TARGETED[f] + P.R2_SUFFIX, pid, max_tokens=96)
        doc.field(f).observations.append(_obs(f, "ocr3_targeted", pid, r.text, r))
    pid = f"r2_amount_in_words_{P.VERSION}"
    rw = client.ask(imgs, P.R2_TARGETED["amount_in_words"] + P.R2_SUFFIX, pid, max_tokens=96)
    words_reads = [w for w in (_words(rw.text), _words(words_r1)) if w is not None]

    if len(set(words_reads)) > 1:
        doc.flags.append("amount_in_words_reads_disagree")
    doc.quality["words_reads"] = [str(w) for w in words_reads]
    doc.quality["line_items_total"] = None if line_total is None else str(line_total)
    derive(doc)

    # R3 adaptive re-read of gated fields on 2× crops
    if adaptive:
        gated = [f for f in SCORED_FIELDS if doc.fields[f].candidate is not None and gates(doc.fields[f], doc)
                 and doc.doc_type.get("is_tax_invoice") is not False]
        if gated:
            _reread(client, img_bytes, doc, gated, P.R2_TARGETED, P.VERSION)
            derive(doc)
    return decide_document(doc, model)


def _page_probes(client, imgs: list[bytes], doc: DocumentEvidence) -> None:
    r = client.ask(imgs, P.R0_QUALITY, P.PROMPT_IDS["R0_quality"], max_tokens=256)
    j = extract_json(r.text) or {}
    doc.quality["patram_readable"] = j.get("readable")
    doc.quality["patram_problems"] = [str(x) for x in (j.get("problems") or [])]
    r = client.ask(imgs, P.R0_INSTRUCTIONS, P.PROMPT_IDS["R0_instr"], max_tokens=256)
    if r.text.strip().upper().rstrip(".") not in {"NONE", ""}:
        doc.instructions_found = [r.text.strip()]
        doc.flags.append("instruction_like_text_on_page")


def _reread(client, img_bytes: bytes, doc: DocumentEvidence, fields: list[str], prompts: dict, version: str) -> None:
    crops = halves_2x(img_bytes)
    for f in fields:
        found = []
        for name, cb in crops:
            pid = f"r3_{f}_{version}"
            r = client.ask([cb], prompts[f] + P.R2_SUFFIX, pid, max_tokens=96,
                           image_ids=[f"{doc.sha256}:{name}_half_2x"])
            found.append(_obs(f, "ocr3_crop", pid, r.text, r, region=f"{name}_half_2x"))
        doc.fields[f].observations += keep_crops(found)


def read_receipt(client, img_bytes: bytes, doc_id: str, model: RiskModel | None = None) -> DocumentEvidence:
    """The same reads, evidence and decision as an invoice, with receipt fields and receipt arithmetic."""
    doc = DocumentEvidence(doc_id=doc_id, sha256=hashlib.sha256(img_bytes).hexdigest())
    doc.quality = image_quality(img_bytes)
    _page_probes(client, [img_bytes], doc)
    pid = f"r1_receipt_{RP.VERSION}"
    r = client.ask([img_bytes], RP.SCHEMA, pid, max_tokens=512)
    j = extract_json(r.text, numbers_as_text=True)
    if not isinstance(j, dict):
        doc.flags.append("schema_extraction_unparseable")
        j = {}
    doc.quality["receipt_parts"] = {k: None if j.get(k) is None else str(j[k])
                                    for k in ("service", "discount", "cash", "change")}
    for f in RECEIPT_FIELDS:
        doc.field(f).observations.append(_obs(f, "kv_schema", pid, j.get(f), r))
    for f in RECEIPT_FIELDS:
        pid = f"r2_{f}_{RP.VERSION}"
        r = client.ask([img_bytes], RP.TARGETED[f] + P.R2_SUFFIX, pid, max_tokens=96)
        doc.field(f).observations.append(_obs(f, "ocr3_targeted", pid, r.text, r))
    derive(doc)
    gated = [f for f in RECEIPT_FIELDS if doc.fields[f].candidate is not None and gates(doc.fields[f], doc)]
    if gated:
        _reread(client, img_bytes, doc, gated, RP.TARGETED, RP.VERSION)
        derive(doc)
    return decide_document(doc, model)


def _part(raw: str | None) -> Decimal | None:
    rd = parse_abstention(raw)
    return None if rd.abstained else parse_receipt_amount(rd.value)


def keep_crops(found: list[Observation]) -> list[Observation]:
    """A field usually lies in one half, so "not on the page" from the other half says nothing. If no half shows
    it, that contradicts the whole-page reads, and both answers stay."""
    seen = [o for o in found if o.asserts_value or o.best_guess or o.abstain_reason != "missing"]
    return seen or found


def derive(doc: DocumentEvidence, checks: bool = True) -> None:
    """Candidates and checks, from the observations alone. checks=False is the ablation without them."""
    for fe in doc.fields.values():
        fe.checks, fe.agreement, fe.candidate, fe.candidate_from_best_guess = [], {}, None, False
    summarise_document(doc, prefer_valid_gstin=checks)
    if not checks:
        return
    q = doc.quality
    if RECEIPT_FIELDS[0] in doc.fields:
        run_receipt_checks(doc, {k: _part(v) for k, v in q["receipt_parts"].items()})
        return
    words = pick_words([Decimal(w) for w in q.get("words_reads", [])], doc.fields["total_amount"].candidate)
    q["words_amount"] = None if words is None else str(words)
    lines = q.get("line_items_total")
    run_checks(doc, words_amount=words, line_items_total=None if lines is None else Decimal(lines))


def reparse(doc: DocumentEvidence, model: RiskModel | None = None) -> DocumentEvidence:
    """Apply the current parser and rules to stored raw answers. No model calls."""
    for fe in doc.fields.values():
        for o in fe.observations:
            rd = parse_abstention(o.raw)
            o.normalised = None if rd.abstained else normalise(fe.field, rd.value)
            o.abstained, o.abstain_reason = rd.abstained, rd.reason
            o.best_guess = normalise(fe.field, rd.best_guess) if rd.best_guess else None
        crops = [o for o in fe.observations if o.operation == "ocr3_crop"]
        fe.observations = [o for o in fe.observations if o.operation != "ocr3_crop"] + keep_crops(crops)
        fe.reasons = []
    derive(doc)
    return decide_document(doc, model)
