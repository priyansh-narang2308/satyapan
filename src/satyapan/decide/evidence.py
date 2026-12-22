"""Field-level evidence graph.

Every value Satyapan reports traces back to Observations (one Patram read each: raw text, normalised value,
operation, prompt version, page/region, abstention reason, best guess, token confidence) and Checks
(deterministic rules with their inputs). Nothing in here calls the model.
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from decimal import Decimal

from satyapan.validate.amounts import parse_figure, parse_words, q2
from satyapan.validate.receipts import parse_receipt_amount
from satyapan.validate.gst import gstin_ok, normalise_gstin, parse_date, state_from_text

NULL_TOKENS = {"", "null", "none", "n/a", "na", "nil", "-", "not available", "not mentioned", "not found"}
RECEIPT_FIELDS = ["receipt_total", "receipt_subtotal", "receipt_tax"]
AMOUNT_FIELDS = {"taxable_value", "total_tax", "total_amount", "cgst", "sgst", "igst"}

# Patram operations (capability family in brackets)
OPS = {
    "kv_schema": "key-value extraction (schema JSON)",
    "ocr3_targeted": "OCR 3.0 targeted read (region by meaning)",
    "ocr3_crop": "OCR 3.0 read of an upscaled crop",
    "ocr3_words": "OCR 3.0 read of the amount in words",
    "table_parse": "element parsing (line-item table)",
    "ask_arith": "Ask Anything (arithmetic / multi-step)",
    "doc_classify": "document classification",
    "quality_report": "OCR 3.0 image-quality report",
    "instruction_probe": "OCR 3.0 read of instruction-like text",
}


def normalise(field_name: str, value) -> str | None:
    """Canonical string form used for agreement and for comparison with ground truth."""
    if value is None:
        return None
    if str(value).strip().strip('"').lower() in NULL_TOKENS:
        return None
    if field_name in RECEIPT_FIELDS:
        v = parse_receipt_amount(value)
        return None if v is None else str(q2(v))
    if field_name in AMOUNT_FIELDS:
        v = parse_figure(value)
        return None if v is None else str(q2(v))
    if field_name.endswith("gstin"):
        return normalise_gstin(value)
    if field_name == "invoice_date":
        d = parse_date(value)
        return d.isoformat() if d else None
    if field_name == "place_of_supply":
        return state_from_text(str(value))
    if field_name == "amount_in_words":
        v = parse_words(str(value))
        return None if v is None else str(q2(v))
    s = re.sub(r"\s+", "", str(value)).upper()
    return s or None


@dataclass
class Observation:
    field: str
    operation: str                 # key of OPS
    prompt_id: str
    raw: str | None                # exact model text for this field
    normalised: str | None = None  # canonical value (None if absent / unparseable / abstained)
    abstained: bool = False
    abstain_reason: str | None = None   # blurred | occluded | missing | conflict | ambiguous | other
    best_guess: str | None = None       # normalised best guess, if the model offered one
    page: int = 1
    region: str | None = None      # semantic region or bbox description when available
    logprob_mean: float | None = None
    logprob_min: float | None = None
    response_key: str | None = None  # cache key of the raw Patram response

    @property
    def asserts_value(self) -> bool:
        return not self.abstained and self.normalised is not None


@dataclass
class Check:
    name: str
    primary: str                   # field this check gates
    supporting: list[str]          # other fields involved (feature only)
    passed: bool | None            # None = not applicable / inputs missing
    detail: str = ""


@dataclass
class FieldEvidence:
    field: str
    observations: list[Observation] = field(default_factory=list)
    checks: list[Check] = field(default_factory=list)
    candidate: str | None = None
    candidate_from_best_guess: bool = False
    agreement: dict = field(default_factory=dict)
    features: dict = field(default_factory=dict)
    risk: float | None = None
    risk_explanation: list = field(default_factory=list)
    status: str | None = None      # ACCEPT | SEND_FOR_REVIEW | ABSTAIN
    reasons: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class DocumentEvidence:
    doc_id: str
    sha256: str
    pages: int = 1
    doc_type: dict = field(default_factory=dict)        # {"title":..., "is_tax_invoice":..., "observation":...}
    instructions_found: list[str] = field(default_factory=list)
    quality: dict = field(default_factory=dict)         # classical metrics + Patram-reported problems
    fields: dict[str, FieldEvidence] = field(default_factory=dict)
    flags: list[str] = field(default_factory=list)
    line_items: list[dict] = field(default_factory=list)

    def field(self, name: str) -> FieldEvidence:
        return self.fields.setdefault(name, FieldEvidence(name))

    def to_dict(self) -> dict:
        d = asdict(self)
        d["fields"] = {k: v.to_dict() for k, v in self.fields.items()}
        return d

    @classmethod
    def from_dict(cls, d: dict) -> "DocumentEvidence":
        fields = {k: FieldEvidence(**{**v, "observations": [Observation(**o) for o in v["observations"]],
                                      "checks": [Check(**c) for c in v["checks"]]}) for k, v in d["fields"].items()}
        return cls(**{**d, "fields": fields})


def summarise_document(doc: DocumentEvidence, prefer_valid_gstin: bool = True) -> None:
    """Pick every field's candidate. When a GSTIN's leading value fails its check digit and exactly one other read
    passes, suggest that one, unless a read gave it to the other party. The reads still disagree, so the
    field is still held: this only changes which value a reviewer sees first."""
    for fe in doc.fields.values():
        summarise_agreement(fe)
    if not prefer_valid_gstin:
        return
    parties = ("supplier_gstin", "buyer_gstin")
    read = {p: {o.normalised for o in doc.fields[p].observations if o.asserts_value} if p in doc.fields else set()
            for p in parties}
    for p, other in (parties, parties[::-1]):
        if not read[p] or gstin_ok(doc.fields[p].candidate):
            continue
        valid = [v for v in read[p] - read[other] if gstin_ok(v)]
        if len(valid) == 1:
            summarise_agreement(doc.fields[p], prefer=valid[0])


def summarise_agreement(fe: FieldEvidence, prefer: str | None = None) -> None:
    """Pick the candidate. Only asserted (non-abstained) values count as support.
    Best guesses are recorded but never count as support for each other."""
    asserted = [o for o in fe.observations if o.asserts_value]
    abst = [o for o in fe.observations if o.abstained]
    nulls = [o for o in fe.observations if not o.abstained and o.normalised is None]
    counts: dict[str, int] = {}
    for o in asserted:
        counts[o.normalised] = counts.get(o.normalised, 0) + 1
    guesses = sorted({o.best_guess for o in abst if o.best_guess})
    if counts:
        top = max(counts.items(), key=lambda kv: (kv[1], kv[0]))
        fe.candidate, fe.candidate_from_best_guess = prefer or top[0], False
    elif guesses:
        fe.candidate, fe.candidate_from_best_guess = guesses[0], True
    else:
        fe.candidate = None
    ops = {o.operation for o in asserted if o.normalised == fe.candidate}
    fe.agreement = {
        "n_observations": len(fe.observations), "n_asserted": len(asserted), "n_abstained": len(abst),
        "n_null": len(nulls), "distinct_values": len(counts), "support": counts.get(fe.candidate, 0),
        "supporting_operations": sorted(ops), "best_guesses": guesses,
        "abstain_reasons": sorted({o.abstain_reason for o in abst if o.abstain_reason}),
    }
