"""Deterministic cross-field checks over the evidence graph (GST invoice domain).
Each check gates exactly one primary field; the other fields it touches only receive a feature."""
from __future__ import annotations

from decimal import Decimal

from satyapan.decide.evidence import Check, DocumentEvidence
from satyapan.validate.gst import check_gstin, parse_date, tax_regime_consistent

ROUND_TOL = Decimal("1.00")   # invoices round the grand total to the rupee
PAISA_TOL = Decimal("0.02")


def _dec(doc: DocumentEvidence, name: str) -> Decimal | None:
    fe = doc.fields.get(name)
    if fe is None or fe.candidate is None or fe.candidate_from_best_guess:
        return None
    try:
        return Decimal(fe.candidate)
    except Exception:
        return None


def _val(doc, name):
    fe = doc.fields.get(name)
    return None if fe is None or fe.candidate_from_best_guess else fe.candidate


def run_checks(doc: DocumentEvidence, words_amount: Decimal | None = None,
               line_items_total: Decimal | None = None) -> list[Check]:
    out: list[Check] = []
    for g in ("supplier_gstin", "buyer_gstin"):
        v = _val(doc, g)
        if v is None:
            out.append(Check(f"{g}_structure", g, [], None, "no candidate"))
            continue
        c = check_gstin(v)
        detail = f"kind={c.kind} checksum={c.checksum_ok} state_known={c.state_known} pan_shape={c.pan_shape_ok}"
        out.append(Check(f"{g}_checksum", g, [], c.checksum_ok, detail))
        out.append(Check(f"{g}_structure", g, [], c.structurally_valid, detail + " (registry not verified)"))
    s, b = _val(doc, "supplier_gstin"), _val(doc, "buyer_gstin")
    out.append(Check("buyer_differs_from_supplier", "buyer_gstin", ["supplier_gstin"],
                     None if not (s and b) else s != b))

    d = _val(doc, "invoice_date")
    dd = parse_date(d) if d else None
    out.append(Check("date_plausible", "invoice_date", [],
                     None if d is None else (dd is not None and 2017 <= dd.year <= 2030), f"{d}"))

    tv, tt, ta = _dec(doc, "taxable_value"), _dec(doc, "total_tax"), _dec(doc, "total_amount")
    cg, sg, ig = _dec(doc, "cgst"), _dec(doc, "sgst"), _dec(doc, "igst")
    out.append(Check("total_equals_taxable_plus_tax", "total_amount", ["taxable_value", "total_tax"],
                     None if None in (tv, tt, ta) else abs(ta - (tv + tt)) <= ROUND_TOL,
                     f"{ta} vs {tv}+{tt}"))
    out.append(Check("words_equal_figures", "total_amount", [],
                     None if None in (ta, words_amount) else abs(ta - words_amount) <= PAISA_TOL,
                     f"figures={ta} words={words_amount}"))
    out.append(Check("tax_equals_components", "total_tax", ["cgst", "sgst", "igst"],
                     None if None in (tt, cg, sg, ig) else abs(tt - (cg + sg + ig)) <= PAISA_TOL,
                     f"{tt} vs {cg}+{sg}+{ig}"))
    out.append(Check("taxable_equals_line_items", "taxable_value", [],
                     None if None in (tv, line_items_total) else abs(tv - line_items_total) <= PAISA_TOL,
                     f"{tv} vs Σlines {line_items_total}"))
    pos = _val(doc, "place_of_supply")
    regime = tax_regime_consistent(s, pos, cg, sg, ig)
    out.append(Check("tax_regime_consistent", "total_tax", ["place_of_supply", "supplier_gstin"], regime,
                     "intra-state→CGST=SGST, inter-state→IGST (heuristic; SEZ/export exceptions)"))
    return _attach(doc, out)


def _attach(doc: DocumentEvidence, out: list[Check]) -> list[Check]:
    for c in out:
        doc.field(c.primary).checks.append(c)
        for f in c.supporting:
            doc.field(f).checks.append(Check(c.name + "(supporting)", f, [c.primary], c.passed, c.detail))
    return out


RUPIAH_TOL = Decimal("100")   # receipts round to the nearest 100 rupiah


def run_receipt_checks(doc: DocumentEvidence, parts: dict[str, Decimal | None]) -> list[Check]:
    """Receipt arithmetic. Prices may already include tax, so the sum may hold with or without the tax line.
    parts: service, discount, cash and change, from the whole-receipt read."""
    total, sub, tax = (_dec(doc, f) for f in ("receipt_total", "receipt_subtotal", "receipt_tax"))
    service, discount = parts.get("service") or Decimal(0), abs(parts.get("discount") or Decimal(0))
    cash, change = parts.get("cash"), parts.get("change")
    adds_up = None
    if total is not None and sub is not None:
        sums = [x + t for x in (sub, sub + service - discount) for t in (Decimal(0), tax or Decimal(0))]
        adds_up = min(abs(total - x) for x in sums) <= RUPIAH_TOL
    detail = f"total={total} subtotal={sub} tax={tax} service={service} discount={discount}"
    return _attach(doc, [
        Check("receipt_adds_up", "receipt_total", ["receipt_tax"], adds_up, detail),
        Check("receipt_adds_up", "receipt_subtotal", [], adds_up, detail),
        Check("cash_minus_change_equals_total", "receipt_total", [],
              None if None in (total, cash, change) else abs(cash - abs(change) - total) <= RUPIAH_TOL,
              f"cash={cash} change={change}"),
        Check("tax_below_total", "receipt_tax", ["receipt_total"],
              None if None in (tax, total) else tax < total),
    ])
