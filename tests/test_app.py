"""The review app, on evidence from the labelled TEST DOUBLE of test_runner.py."""
import json
import re

import pytest
from fastapi.testclient import TestClient

from app.server import create_app
from satyapan.datagen.invoice import SCORED_FIELDS
from satyapan.evaluate.runner import Runner
from test_runner import DOUBLE, build


@pytest.fixture()
def env(tmp_path):
    run = Runner(tmp_path, expected_source=DOUBLE)
    run.read("dev", build(tmp_path, "dev", 3, 5))
    return run, TestClient(create_app(run))


URL = "/api/sets/dev/documents/dev-0000"


def test_nothing_is_accepted_before_calibration_and_the_double_is_labelled(env):
    _, c = env
    s = c.get("/api/status").json()
    assert s["splits"] == ["dev"] and not s["calibrated"] and not s["is_patram"]
    assert {f["status"] for f in c.get(URL).json()["fields"]} == {"SEND_FOR_REVIEW"}
    e = c.get(URL + "/export").json()
    assert not e["complete"] and all(v["value"] is None and v["suggestion"] for v in e["fields"].values())


def test_once_only_sets_stay_hidden_until_evaluated(env):
    run, c = env
    run.read("certify", build(run.root, "certify", 2, 6))
    assert c.get("/api/status").json()["hidden_splits"] == ["certify"]
    for tail in ("", "/certify-0000", "/certify-0000/image", "/certify-0000/answers", "/certify-0000/export"):
        assert c.get("/api/sets/certify/documents" + tail).status_code == 403
    (run.results / "certify").mkdir()
    (run.results / "certify/metrics.json").write_text("{}")
    assert c.get("/api/sets/certify/documents").status_code == 200


def test_reviews_complete_a_document_and_history_is_kept(env):
    run, c = env
    for f in SCORED_FIELDS:
        assert c.post(URL + "/reviews", json={"field": f, "action": "confirm"}).status_code == 200
    r = c.post(URL + "/reviews", json={"field": "total_amount", "action": "correct", "value": "Rs. 1,23,456.5"})
    assert r.json()["value"] == "123456.50"
    c.post(URL + "/reviews", json={"field": "buyer_gstin", "action": "not_on_document"})
    e = c.get(URL + "/export").json()
    assert e["complete"] and e["fields"]["total_amount"]["value"] == "123456.50"
    assert e["fields"]["buyer_gstin"] == {"value": None, "decided_by": "person", "action": "not_on_document"}
    assert len((run.results / "reviews/dev.jsonl").read_text().splitlines()) == len(SCORED_FIELDS) + 2
    assert c.get("/api/sets/dev/documents").json()[0] == {
        "doc_id": "dev-0000", "open": 0, "problems": 0, "invoice_number": e["fields"]["invoice_number"]["value"]}


def test_bad_input_is_refused(env):
    _, c = env
    post = lambda **b: c.post(URL + "/reviews", json=b)
    assert post(field="total_amount", action="correct", value="hello").status_code == 422
    assert post(field="buyer_gstin", action="correct", value="GARBAGE").status_code == 422
    assert post(field="nope", action="confirm").status_code == 422
    assert "check digit" in post(field="buyer_gstin", action="correct", value="27AAPFU0939F1ZX").json()["warning"]
    assert c.get("/api/sets/..%2F..%2Fetc/documents").status_code == 404
    assert c.get("/api/sets/dev/documents/dev-9999/image").status_code == 404
    assert c.get("/", headers={"host": "evil.example"}).status_code == 400
    assert "script-src 'self'" in c.get("/api/status").headers["content-security-policy"]


def test_evidence_from_another_model_is_refused(env):
    run, _ = env
    r = TestClient(create_app(Runner(run.root))).get("/api/sets/dev/documents")
    assert r.status_code == 409 and "refusing evidence" in r.json()["detail"]


def test_nothing_is_accepted_until_the_frozen_system_is_certified(env):
    run, c = env
    statuses = lambda: {f["status"] for f in c.get(URL).json()["fields"]}
    (run.results / "frozen.json").write_text(json.dumps({"frozen_sha256": "a"}))
    (run.results / "certify").mkdir(exist_ok=True)
    for sha, ok, accepts in (("a", False, False), ("b", True, False), ("a", True, True)):
        (run.results / "certify/metrics.json").write_text(json.dumps({"frozen_sha256": sha, "systems": {"S": {"certified": ok}}}))
        assert ("ACCEPT" in statuses()) is accepts and c.get("/api/status").json()["calibrated"] is accepts


def test_only_the_system_frozen_now_counts_and_the_second_set_can_release_it(env):
    from satyapan.release import certified
    run, _ = env
    res = run.results
    rep = lambda sha, ok: json.dumps({"frozen_sha256": sha, "systems": {"S": {"certified": ok}}})
    for s in ("certify", "certify2"):
        (res / s).mkdir(exist_ok=True)
    (res / "frozen.json").write_text(json.dumps({"frozen_sha256": "new"}))
    (res / "certify/metrics.json").write_text(rep("old", True))
    (res / "certify2/metrics.json").write_text(rep("new", False))
    assert not certified(res)
    (res / "certify2/metrics.json").write_text(rep("new", True))
    assert certified(res)
    for s in ("certify", "certify2"):
        (res / s / "metrics.json").unlink()


def test_both_pages_are_served_and_load_only_local_files(env):
    _, c = env
    for path, asset in (("/", "landing"), ("/review", "review")):
        r = c.get(path)
        assert r.status_code == 200 and f"/static/{asset}.css" in r.text and f"/static/{asset}.js" in r.text
        assert "style=" not in r.text and "http://" not in r.text and "https://" not in r.text   # the policy would block them
        assert "font-src 'self'" in r.headers["content-security-policy"]
        for ref in re.findall(r'(?:src|href|srcset)="(/static/[^"]+)"', r.text):
            assert c.get(ref).status_code == 200, ref


def test_landing_page_numbers_come_from_the_stored_reports():
    from scripts import build_site_data as b
    site = json.loads(b.OUT.read_text())
    assert site == json.loads(json.dumps(b.data()))
    page, sets = (b.ROOT / "app/static/landing.html").read_text(), site["sets"]
    cert, new, shop = (sets[k] for k in ("certify2", "test_heldout", "cord_test"))
    first = b.scored("certify", b.FIVE)["systems"]["S"]["unsafe"]
    every = sum(x["accepted"] for x in map(json.loads, open(b.ROOT / "results/certify2/per_field.jsonl")) if x["system"] == "S")
    for text in (f"{cert['documents']} invoices that Satyapan had never seen", f"{cert['values']:,} values: two GSTINs", f"let {first} unsafe values through",
                 f"{cert['correct_values_sent_to_a_person']} correct values", f"{every / cert['documents'] / 8:.0%} were accepted",
                 f"On {new['documents']} invoices", f"only {new['systems']['S']['accepted']} of {new['values']:,} values, and {new['systems']['S']['unsafe']} was unsafe",
                 f"{shop['documents']} real shop receipts, {shop['systems']['S']['unsafe']} of the {shop['systems']['S']['accepted']} values"):
        assert text in page, text


def test_a_changed_evidence_file_is_read_again(env):
    """The app keeps a loaded set in memory, so it must notice when the evidence on disk changes."""
    r, client = env
    split = client.get("/api/status").json()["splits"][0]
    before = client.get(f"/api/sets/{split}/documents").json()
    p = r.evidence_path(split)
    p.write_text("".join(p.read_text().splitlines(keepends=True)[:-1]))
    assert len(client.get(f"/api/sets/{split}/documents").json()) == len(before) - 1
