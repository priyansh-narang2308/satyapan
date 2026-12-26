"""Prompts for the CORD receipt benchmark. Refined on CORD `validation` only, never on `test`.
Frozen as rc1 on 26 Dec after 20 validation receipts, before any test receipt was read."""

VERSION = "rc1"
AMOUNT = 'as a string, exactly as printed, keeping every dot and comma'
SCHEMA = (
    "Extract these amounts from this receipt as one JSON object. Use exactly these keys:\n"
    f'- "receipt_total": the final total to pay, {AMOUNT}\n'
    f'- "receipt_subtotal": the subtotal before tax and service charge, {AMOUNT}\n'
    f'- "receipt_tax": the tax amount, {AMOUNT}\n'
    f'- "service": the service charge, {AMOUNT}\n'
    f'- "discount": the total discount, {AMOUNT}\n'
    f'- "cash": the cash the customer paid, {AMOUNT}\n'
    f'- "change": the change given back, {AMOUNT}\n'
    "If an amount is not on the receipt, use null. If a value cannot be read with certainty, write "
    "\"I don't know: <reason>. Best guess <value>\" as that amount's value."
)
TARGETED = {
    "receipt_total": "Only the final total to pay on this receipt, exactly as printed. Nothing else.",
    "receipt_subtotal": "Only the subtotal before tax and service charge, exactly as printed. Nothing else.",
    "receipt_tax": "Only the tax amount, exactly as printed. Nothing else.",
}
