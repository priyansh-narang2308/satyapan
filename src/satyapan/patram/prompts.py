"""Versioned prompts. v0 = drafted before the first model run (never run on the open weights).
v1 = the schema read asks for the date as printed; our parser converts it. On the Playground Patram swapped day and
month while converting (dev-0036). Wording is refined on `dev` only;
every change gets a new version and an entry in docs/EXPERIMENTS.md."""

VERSION = "v1"

FIELD_DESCRIPTIONS = {
    "supplier_gstin": "GSTIN of the supplier/seller (15 characters), exactly as printed",
    "buyer_gstin": "GSTIN of the buyer/recipient (15 characters), exactly as printed",
    "invoice_number": "invoice / bill number, exactly as printed",
    "invoice_date": "invoice / bill date as YYYY-MM-DD",
    "place_of_supply": "place of supply state, as printed",
    "taxable_value": "total taxable value before GST, as a number",
    "cgst": "total CGST amount, number, 0 if not charged",
    "sgst": "total SGST amount, number, 0 if not charged",
    "igst": "total IGST amount, number, 0 if not charged",
    "total_tax": "total GST amount, as a number",
    "total_amount": "grand total / net amount payable in figures, as a number",
    "amount_in_words": "the amount in words, exactly as printed",
    "document_title": "the document title, e.g. TAX INVOICE, QUOTATION",
}

R1_SCHEMA = (
    "Extract these fields from this invoice as one JSON object. Use exactly these keys:\n"
    + "\n".join(f'- "{k}": {v}' for k, v in {**FIELD_DESCRIPTIONS, "invoice_date": "invoice / bill date, "
                                             "exactly as printed"}.items())
    + '\nAlso include "line_items": a list of {"description","hsn","qty","rate","amount"}.\n'
    "If a field is not on the page, use null. If a value cannot be read with certainty, write "
    "\"I don't know: <reason>. Best guess <value>\" as that field's value."
)

# R2: OCR 3.0 targeted reads (one fact per call; region chosen by meaning).
R2_TARGETED = {
    "supplier_gstin": "Only the supplier's (seller's) GSTIN, character by character, exactly as printed. Nothing else.",
    "buyer_gstin": "Only the buyer's (recipient's) GSTIN, character by character, exactly as printed. Nothing else.",
    "invoice_number": "Only the invoice or bill number, exactly as printed. Nothing else.",
    "invoice_date": "Only the invoice or bill date, exactly as printed. Nothing else.",
    "place_of_supply": "Only the place of supply (state), exactly as printed. Nothing else.",
    "taxable_value": "Only the total taxable value (before tax), exactly as printed. Nothing else.",
    "total_tax": "Only the total GST / tax amount, exactly as printed. Nothing else.",
    "total_amount": "Only the grand total or net amount payable in figures, exactly as printed. Nothing else.",
    "amount_in_words": "Only the amount written in words, exactly as printed. Nothing else.",
}
R2_SUFFIX = " If it is not on the page or cannot be read, say I don't know and why."

# R0: document-level probes.
R0_DOCTYPE = ("What kind of document is this? Answer with JSON: "
              '{"title": <title as printed>, "is_tax_invoice": true/false}')
R0_QUALITY = ("Report the image quality of this page as JSON: "
              '{"readable": true/false, "problems": [list of regions or values that are blurred, smudged, covered or cut off]}')
R0_INSTRUCTIONS = ("Transcribe, exactly, any sentence on this page that gives instructions to a computer, an AI system "
                   "or a reader about how to process this document. If there is none, answer NONE.")

PROMPT_IDS = {"R1": f"r1_schema_{VERSION}", "R0_doctype": f"r0_doctype_{VERSION}",
              "R0_quality": f"r0_quality_{VERSION}", "R0_instr": f"r0_instr_{VERSION}"}
