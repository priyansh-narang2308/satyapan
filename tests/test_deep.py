"""The deep read, with a scripted stand-in for the model. These tests check our code, not Patram."""
import json
from decimal import Decimal

import pytest

from satyapan import deep
from satyapan.patram.client import PatramClient

RECS = deep.build()


def test_selection_is_balanced_and_unread():
    assert len(RECS) == 8 and [deep.words_match(r) for r in RECS] == [False, True] * 4
    assert all(int(r["doc_id"].split("-")[1]) >= 20 for r in RECS)
    assert RECS == [json.loads(l) for l in (deep.ROOT / "data/manifests/deep.jsonl").read_text().splitlines()]


def right_answers(r, same):
    p, t = r["printed"], r["truth"]
    mask = lambda g: "X" * 11 + g[-4:]
    gap = abs(deep.parse_words(p["amount_in_words"]) - Decimal(p["total_amount"]))
    return {"markdown": f"# TAX INVOICE\n{t['supplier_gstin']} {t['buyer_gstin']} No {t['invoice_number']}\n"
                        f"{p['taxable_value']} | {Decimal(p['total_amount']):,}",
            "table": "| Item | Amount |\n|---|---|\n" + "\n".join(f"| x | {Decimal(i['taxable']):,} |" for i in r["items"]),
            "masked": json.dumps({"supplier": mask(t["supplier_gstin"]), "buyer": mask(t["buyer_gstin"])}),
            "words": "YES. Both agree." if deep.words_match(r) else "NO. They differ.", "follow_up": str(gap),
            "absent": "I don't know. The invoice does not show a vehicle number.",
            "pair": json.dumps({"same_invoice": same})}


@pytest.mark.parametrize("rec", RECS, ids=lambda r: r["doc_id"])
def test_score_right_and_wrong(rec):
    row = {"same_invoice": True, "answers": right_answers(rec, True)}
    assert all(x == n for x, n in deep.score(rec, row).values())
    wrong = {"markdown": "", "table": "", "masked": rec["truth"]["supplier_gstin"] + rec["truth"]["buyer_gstin"],
             "words": "NO" if deep.words_match(rec) else "YES", "follow_up": "I don't know", "absent": "KA01AB1234",
             "pair": "not json"}
    assert all(x == 0 for x, _ in deep.score(rec, {"same_invoice": True, "answers": wrong}).values())


def test_read_all_sends_history_and_two_images(tmp_path):
    bodies = []

    def model(body):
        bodies.append(body)
        return {"choices": [{"message": {"content": "NO"}, "finish_reason": "stop"}]}
    out = tmp_path / "deep.jsonl"
    assert deep.read_all(deep.ROOT, PatramClient(transport=model, cache_dir=tmp_path / "c"), out) == 8
    assert len(bodies) == 56 and len(out.read_text().splitlines()) == 8
    images = [sum(c["type"] == "image_url" for m in b["messages"] if m["role"] == "user" for c in m["content"]) for b in bodies]
    assert sorted(set(images)) == [1, 2] and images.count(2) == 8
    talk = [b["messages"] for b in bodies if len(b["messages"]) == 3]
    assert len(talk) == 8 and [m["role"] for m in talk[0]] == ["user", "assistant", "user"]
    assert talk[0][0]["content"][0]["type"] == "image_url" and talk[0][1]["content"] == "NO"


def test_history_changes_the_key_only_when_given(tmp_path):
    n = []
    c = PatramClient(transport=lambda b: n.append(b) or {"choices": [{"message": {"content": "a"}}]}, cache_dir=tmp_path)
    plain = c.ask([b"i"], "q", "p")
    assert plain.key == c._key([b"i"], "p", "q", dict(max_tokens=1024, temperature=0.0, logprobs=True, top_logprobs=3))
    assert c.ask([b"i"], "q", "p", history=[("x", "y")]).key != plain.key and len(n) == 2
