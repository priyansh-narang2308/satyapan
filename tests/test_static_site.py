"""The online review desk answers from files and JavaScript. Here it gets the same requests as the real app, and must give
the same answers. Uses the stored Patram reads of the 20 pilot invoices."""
import functools
import json
import shutil
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright

from app.server import create_app
from deploy.space import build
from satyapan.datagen.invoice import SCORED_FIELDS
from satyapan.evaluate.runner import ROOT, Runner

DOCS = "/api/sets/dev/documents"
TYPED = {"amount": ["Rs. 1,23,456.5", "₹ 27,541.00", "1.005", "0.995", "12", "-45.10", "(500)", "2.5 lakh", "1.23456789 crore", "3 lacs",
                    "INR 99.994", "99.995", "007", "abc", "", "nil", "-", "n/a", "12/-", "१२३.४५", "1 234", "9999999999999.999", '"null"', "Rs 5.5.5"],
         "gstin": ["07BVOPI5665M1ZT", "07bvo pi5665-m1zt", "07BV0PI5665M1ZT", "SHORT", "07BVOPI5665M1Z!", "none", "  "],
         "invoice_date": ["2026-05-10", "10/05/2026", "10-5-26", "10 May 2026", "10-May-26", "May 10, 2026", "31/02/2026", "29.02.2024", "29.02.2023",
                          "10 Foo 2026", "10May2026", "2026-13-01", "1/1/99", "September 5 2026", "5 Sept. 2026", "x", "00/01/2026", "1 1 100"],
         "place_of_supply": ["Delhi", "07", "Delhi (07)", "27-Maharashtra", "Tamil Nadu (TN)", "tamil", "Goa", "goa.", "Andhra Pradesh", "25", "98",
                             "Dadra", "uttar", "Uttarakhand", "123", "Nowhere", "(DL)", "maha"],
         "invoice_number": [" inv / 001 ", "abc-9", "null", "Not Found", "ß1"]}


@pytest.fixture(scope="module")
def both(tmp_path_factory):
    t = tmp_path_factory.mktemp("site")
    (t / "results/evidence").mkdir(parents=True)
    shutil.copy(ROOT / "results/evidence/dev.jsonl", t / "results/evidence")
    run = Runner(ROOT, results=t / "results")
    build(t / "site", run, ("dev",))
    handler = functools.partial(SimpleHTTPRequestHandler, directory=str(t / "site"))
    handler.func.log_message = lambda *a: None
    s = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        page = b.new_page()
        page.problems = []
        page.on("pageerror", lambda e: page.problems.append(str(e)))
        page.on("console", lambda m: page.problems.append(m.text) if m.type == "error" else None)
        page.base = f"http://127.0.0.1:{s.server_port}"
        page.goto(page.base + "/review.html")
        page.wait_for_selector("#main:not([hidden])")
        yield page, TestClient(create_app(run)), t / "site"
        b.close()
    s.shutdown()


def ask(page, calls):
    return page.evaluate("""async (calls) => { const out = []; for (const [path, body] of calls) {
      const r = await fetch(path, body ? {method: "POST", body: JSON.stringify(body)} : undefined); out.push([r.status, await r.json()]); } return out; }""", calls)


def same(page, client, calls):
    got = ask(page, calls)
    for (path, body), (status, answer) in zip(calls, got):
        r = client.post(path, json=body) if body else client.get(path)
        want = r.json()
        for x in (want, answer):
            x.pop("at", None) if isinstance(x, dict) else None
            for f in x.get("fields", []) if isinstance(x, dict) and isinstance(x.get("fields"), list) else []:
                (f["review"] or {}).pop("at", None)
        assert (status, answer) == (r.status_code, want), (path, body)


def test_every_read_matches_the_app(both):
    page, client, _ = both
    ids = [d["doc_id"] for d in client.get(DOCS).json()]
    assert len(ids) == 20
    same(page, client, [["/api/status", None], [DOCS, None], ["/api/sets/certify/documents", None], [DOCS + "/nope", None]]
         + [[f"{DOCS}/{i}{tail}", None] for i in ids for tail in ("", "/answers", "/export")])


def test_every_edit_matches_the_app(both):
    page, client, _ = both
    u, calls = DOCS + "/dev-0000", []
    for f in SCORED_FIELDS:
        kind = "gstin" if f.endswith("gstin") else f if f in TYPED else "amount"
        calls += [[u + "/reviews", {"field": f, "action": "correct", "value": v}] for v in TYPED[kind]]
    calls += [[u + "/reviews", {"field": "cgst", "action": "confirm"}], [u, None], [u + "/export", None], [DOCS, None]]
    calls += [[f"{DOCS}/dev-0003/reviews", {"field": f, "action": a}] for f in SCORED_FIELDS for a in ("confirm", "not_on_document")]
    same(page, client, calls + [[DOCS, None], [f"{DOCS}/dev-0003/export", None]])


def test_pages_work_and_edits_survive_a_reload(both):
    page, _, site = both
    page.evaluate("localStorage.clear()")
    page.goto(page.base + "/review.html")
    page.wait_for_selector("#main:not([hidden])")
    page.evaluate("document.getElementById('image').decode()")
    assert "Your edits stay in this browser" in page.inner_text("header")
    page.locator("#groups .btn.main, #groups .quick").first.click()
    page.locator("#toast", has_text="saved").wait_for()
    page.reload()
    page.wait_for_selector("#main:not([hidden])")
    assert ask(page, [[DOCS, None]])[0][1][0]["open"] == 7
    page.goto(page.base + "/index.html")
    page.wait_for_selector(".plot")
    page.click('a[href="/review.html"]')
    page.wait_for_selector("#main:not([hidden])")
    assert page.problems == []


def test_the_bundle_holds_only_what_may_be_shown(both):
    _, _, site = both
    names = [p.relative_to(site).as_posix() for p in site.rglob("*") if p.is_file()]
    assert not [n for n in names if any(x in n for x in ("certify", "heldout", "stress", "reviews", ".DS_Store"))]
    assert len([n for n in names if n.endswith(".png")]) == 20
    assert "review" not in json.loads((site / "data/dev/dev-0000.json").read_text())["fields"][0]
    for page_ in ("index.html", "review.html"):       # only pictures and fonts may come from elsewhere
        text = (site / page_).read_text()
        assert "script-src 'self';" in text and "connect-src 'self';" in text and text.count("hf.co") == 2
