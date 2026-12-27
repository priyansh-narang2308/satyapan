"""Build the online review desk, a folder of plain files that needs no server, and put it on a free Hugging Face Space.

usage: PYTHONPATH=src:. python deploy/space.py FOLDER                 build only
       uvx --with huggingface_hub python deploy/upload.py FOLDER USER/satyapan

The pages are the app's own. What the server would answer is written to files here, and deploy/static_api.js replies from
them. Every set listed in SETS is synthetic and has already been scored; the real receipts are left out.
"""
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

from fastapi.testclient import TestClient

from app.server import CSP, HOLDS, create_app
from satyapan.datagen.invoice import SCORED_FIELDS
from satyapan.evaluate.runner import ROOT, Runner
from satyapan.validate.gst import CURRENT_STATE_CODES

SETS = ("calib", "certify2", "stress", "test_heldout", "dev")
STORE = "https://*.hf.co"      # Hugging Face sends larger images and fonts from here, by region
NOTE = "Online demo with stored answers. Your edits stay in this browser."


def swap(text: str, *pairs) -> str:
    for old, new in pairs:
        if old not in text:
            raise SystemExit(f"the page changed; {old!r} was not found")
        text = text.replace(old, new)
    return text


def dump(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")))


def build(out: Path, runner: Runner | None = None, sets=SETS) -> None:
    if out.exists() and any(out.iterdir()):
        raise SystemExit(f"{out} is not empty")
    runner = runner or Runner()
    shutil.copytree(ROOT / "app/static", out / "static", ignore=shutil.ignore_patterns(".DS_Store"))
    for f in ("LICENSE", "NOTICE", "deploy/README.md"):
        shutil.copy(ROOT / f, out)
    shutil.copy(ROOT / "deploy/static_api.js", out / "static")
    csp = swap(CSP, ("img-src 'self'", f"img-src 'self' {STORE}"), ("font-src 'self'", f"font-src 'self' {STORE}"))
    head = ('<meta charset="utf-8">', f'<meta charset="utf-8">\n<meta http-equiv="Content-Security-Policy" content="{csp}">\n'
                                      '<meta name="referrer" content="no-referrer">\n<script src="/static/static_api.js"></script>')
    (out / "index.html").write_text(swap((out / "static/landing.html").read_text(), head, ('href="/review"', 'href="/review.html"')))
    (out / "review.html").write_text(swap((out / "static/review.html").read_text(), head, ('href="/"', 'href="/index.html"'),
                                          ('<p id="source"></p>', f'<p id="source"></p>\n  <p>{NOTE}</p>')))
    (out / "static/landing.html").unlink()
    (out / "static/review.html").unlink()
    js = out / "static/review.js"
    js.write_text(swap(js.read_text(), ('$("image").src = url("/image")', '$("image").src = `/data/${S.split}/${id}.png`')))

    # A browser may keep old files, so every address carries the version of the whole folder and old and new never mix.
    files = sorted(x for x in (out / "static").rglob("*") if x.is_file())
    version = hashlib.sha256(b"".join(x.read_bytes() for x in files)).hexdigest()[:10]
    for x in [out / "index.html", out / "review.html", *(x for x in files if x.suffix in (".js", ".css"))]:
        x.write_text(re.sub(r"/static/[\w./-]+\.(?:js|css|json|webp|woff2|svg)\b", lambda m: f"{m[0]}?v={version}", x.read_text()))

    c = TestClient(create_app(runner))
    get = lambda p: c.get(p).raise_for_status().json()
    s = get("/api/status")
    if set(sets) - set(s["splits"]):
        raise SystemExit(f"not all of {sets} can be shown")
    dump(out / "data/status.json", dict(s, splits=list(sets), hidden_splits=[], current_states=list(CURRENT_STATE_CODES.items())))
    for split in sets:
        index, recs = [], runner.manifest(split)
        for d in get(f"/api/sets/{split}/documents"):
            i = d["doc_id"]
            doc = get(f"/api/sets/{split}/documents/{i}")
            for f in doc["fields"]:
                del f["review"]                 # never publish the reviews made on this computer
            assert recs[i]["source"] == "synthetic", i
            open_ = {f["field"]: f["reasons"] not in HOLDS for f in doc["fields"] if f["status"] != "ACCEPT"}
            number = next(f["candidate"] for f in doc["fields"] if f["field"] == "invoice_number")
            index.append({"doc_id": i, "invoice_number": number, "fields": open_})
            dump(out / f"data/{split}/{i}.json", doc)
            dump(out / f"data/{split}/{i}.answers.json", get(f"/api/sets/{split}/documents/{i}/answers"))
            shutil.copy(runner.root / recs[i]["image"], out / f"data/{split}/{i}.png")
        dump(out / f"data/{split}/index.json", index)
    assert len(SCORED_FIELDS) == 8


if __name__ == "__main__":
    build(Path(sys.argv[1]))
