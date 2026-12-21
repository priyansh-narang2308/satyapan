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
