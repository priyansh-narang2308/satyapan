from satyapan.extract.parse import parse_abstention, extract_json

def test_playground_abstention_example():
    r = parse_abstention("I don’t know: the amount is blurred. Best guess ₹28,450, which the subtotal confirms.")
    assert r.abstained and r.reason == "blurred" and r.best_guess.startswith("₹28,450")

def test_plain_and_null():
    assert parse_abstention("27AAPFU0939F1ZV").value == "27AAPFU0939F1ZV"
    assert parse_abstention("null").value is None and parse_abstention(None).value is None

def test_missing_reason():
    r = parse_abstention("I don't know - the buyer GSTIN is not on the page.")
    assert r.abstained and r.reason == "missing" and r.best_guess is None

def test_json_repair():
    assert extract_json('Here:\n```json\n{"a": 1, "b": [1,2,],}\n```') == {"a": 1, "b": [1, 2]}
    assert extract_json('{"a": "x}y", "b": {"c": 2}} trailing') == {"a": "x}y", "b": {"c": 2}}
    assert extract_json('{"a": 1, "b": {"c": 2') == {"a": 1, "b": {"c": 2}} or extract_json('{"a": 1, "b": {"c": 2') is None


# Strings below are verbatim Patram 1.5 Playground outputs (data/playground/results.jsonl).
def test_blur_tags_are_abstentions():
    r = parse_abstention("<heavy_blur></heavy_blur>")
    assert r.abstained and r.value is None and r.best_guess is None and r.reason == "blurred"
    r = parse_abstention('{"answer": "<heavy_blur>445/25-26?</heavy_blur>"}')
    assert r.abstained and r.value is None and r.best_guess == "445/25-26"
    r = parse_abstention("<partial_blur>23AEWCE62922X</partial_blur>")
    assert r.abstained and r.best_guess == "23AEWCE62922X"

def test_partly_tagged_and_unknown_tags_are_not_clean_reads():
    r = parse_abstention("INV<partial_blur>12</partial_blur>")
    assert r.abstained and r.best_guess == "INV12"
    assert parse_abstention("<smear>12</smear>").abstained

def test_free_text_refusals():
    r = parse_abstention("The invoice/bill date isn't shown on this document. The page lists the invoice number (INV648328).")
    assert r.abstained and r.reason == "missing" and r.best_guess is None
    r = parse_abstention("The \"Taxable Value\" line is covered by a dark smudge, so I can't read the number.")
    assert r.abstained and r.value is None

def test_json_wrapper_and_ordinary_values_survive():
    assert parse_abstention('{"supplier_gstin": "27AAPFU0939F1ZV"}').value == "27AAPFU0939F1ZV"
    assert parse_abstention('{"answer": null}').value is None
    assert not parse_abstention("Dadra and Nagar Haveli and Daman and Diu").abstained
