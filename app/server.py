"""Satyapan review app: shows stored Patram evidence, the decision for each field, and records a person's review.

usage: PYTHONPATH=src:. python -m uvicorn app.server:app --port 8321

It never calls the model and never invents a value. A split that may be used only once (certify, test_heldout,
stress) stays hidden until the runner has evaluated it. Reviews are appended to results/reviews/<split>.jsonl.
"""
from __future__ import annotations

import copy
import json
import re
from datetime import datetime, timezone
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from satyapan.datagen.invoice import SCORED_FIELDS
from satyapan.decide.evidence import DocumentEvidence, normalise
from satyapan.decide.policy import ACCEPT, REVIEW, RULES, decide_document
from satyapan.evaluate.runner import ONCE_ONLY, PATRAM, ROOT, Runner
from satyapan.validate.gst import STATE_CODES, check_gstin

STATIC = ROOT / "app" / "static"
CSP = "default-src 'none'; img-src 'self'; style-src 'self'; script-src 'self'; connect-src 'self'; font-src 'self'; base-uri 'none'"


class Review(BaseModel):
    field: str
    action: Literal["confirm", "correct", "not_on_document"]
    value: str | None = Field(None, max_length=200)


HOLDS = (["waiting_for_certification"], ["field_has_no_cross_check"])   # nothing is wrong; a person still confirms


def certified(runner: Runner) -> bool:
    """True once the frozen system has passed on the certify set. Until then nothing is accepted automatically."""
    f, m = runner.results / "frozen.json", runner.results / "certify" / "metrics.json"
    if not (f.exists() and m.exists()):
        return False
    rep = json.loads(m.read_text())
    return rep["frozen_sha256"] == json.loads(f.read_text())["frozen_sha256"] and rep["systems"]["S"]["certified"] is True


def decided(doc: DocumentEvidence, released: bool) -> DocumentEvidence:
    d = decide_document(copy.deepcopy(doc), RULES)
    for fe in d.fields.values():
        if fe.status == ACCEPT and not released:
            fe.status, fe.reasons = REVIEW, ["waiting_for_certification"]
    return d


def create_app(runner: Runner | None = None) -> FastAPI:
    runner = runner or Runner()
    app = FastAPI(title="Satyapan", docs_url=None, redoc_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"])

    @app.middleware("http")
    async def headers(request, call_next):
        r = await call_next(request)
        r.headers.update({"Content-Security-Policy": CSP, "X-Content-Type-Options": "nosniff",
                          "Referrer-Policy": "no-referrer", "Cache-Control": "no-cache"})
        return r

    def hidden(split: str) -> bool:
        return split in ONCE_ONLY and not (runner.results / split / "metrics.json").exists()

    def splits() -> list[str]:
        d = runner.results / "evidence"
        return sorted(p.stem for p in d.glob("*.jsonl")) if d.exists() else []

    cache: dict[str, tuple] = {}

    def stamp(split: str) -> tuple:
        """Changes whenever a file that the answer depends on changes."""
        files = (runner.evidence_path(split), runner.root / "data" / "manifests" / f"{split}.jsonl",
                 runner.results / "frozen.json", runner.results / "certify" / "metrics.json")
        return tuple((f.stat().st_mtime_ns, f.stat().st_size) if f.exists() else None for f in files)

    def load(split: str) -> tuple[dict[str, DocumentEvidence], dict]:
        if split not in splits():
            raise HTTPException(404, "There is no evidence for this set.")
        if hidden(split):
            raise HTTPException(403, "This test set stays hidden until it has been evaluated.")
        now = stamp(split)
        if split in cache and cache[split][0] == now:
            return cache[split][1]
        try:
            docs, recs, _ = runner.load(split)
        except SystemExit as e:  # the runner refuses evidence it cannot trust; show its reason
            raise HTTPException(409, str(e)) from None
        released = certified(runner)
        cache[split] = now, ({d.doc_id: decided(d, released) for d in docs}, recs)
        return cache[split][1]

    def one(split: str, doc_id: str) -> tuple[DocumentEvidence, dict]:
        docs, recs = load(split)
        if doc_id not in docs:
            raise HTTPException(404, "There is no evidence for this document.")
        return docs[doc_id], recs[doc_id]

    def reviews(split: str) -> dict[tuple[str, str], dict]:
        """The latest review of each field; the file keeps all of them."""
        p = runner.results / "reviews" / f"{split}.jsonl"
        rows = map(json.loads, p.read_text().splitlines()) if p.exists() else ()
        return {(r["doc_id"], r["field"]): r for r in rows}

    def open_fields(d: DocumentEvidence, rv: dict) -> int:
        return sum(d.fields[f].status != ACCEPT and (d.doc_id, f) not in rv for f in SCORED_FIELDS)

    def problems(d: DocumentEvidence, rv: dict) -> int:
        """Open fields with something wrong, as opposed to fields that only wait for a person."""
        return sum(d.fields[f].status != ACCEPT and (d.doc_id, f) not in rv
                   and d.fields[f].reasons not in HOLDS for f in SCORED_FIELDS)

    @app.get("/api/status")
    def status():
        return {"splits": [s for s in splits() if not hidden(s)], "hidden_splits": [s for s in splits() if hidden(s)],
                "source": runner.expected_source, "is_patram": runner.expected_source == PATRAM,
                "calibrated": certified(runner), "states": STATE_CODES}

    @app.get("/api/sets/{split}/documents")
    def documents(split: str):
        docs, _ = load(split)
        rv = reviews(split)
        return [{"doc_id": d.doc_id, "open": open_fields(d, rv), "problems": problems(d, rv),
                 "invoice_number": (rv.get((d.doc_id, "invoice_number")) or {"value": d.fields["invoice_number"].candidate})["value"]}
                for d in docs.values()]

    @app.get("/api/sets/{split}/documents/{doc_id}")
    def document(split: str, doc_id: str):
        d, _ = one(split, doc_id)
        rv = reviews(split)
        out = d.to_dict()
        out["fields"] = [dict(out["fields"][f], review=rv.get((doc_id, f))) for f in SCORED_FIELDS]
        return out

    @app.get("/api/sets/{split}/documents/{doc_id}/image")
    def image(split: str, doc_id: str):
        _, rec = one(split, doc_id)
        return FileResponse(runner.root / rec["image"], media_type="image/png")

    @app.get("/api/sets/{split}/documents/{doc_id}/answers")
    def answers(split: str, doc_id: str):
        """The generator's ground truth. It exists only because these documents are synthetic."""
        _, rec = one(split, doc_id)
        return {f: {"truth": normalise(f, rec["truth"][f]), "expected": rec["expected"][f]} for f in SCORED_FIELDS}

    @app.post("/api/sets/{split}/documents/{doc_id}/reviews")
    def review(split: str, doc_id: str, body: Review):
        d, _ = one(split, doc_id)
        if body.field not in SCORED_FIELDS:
            raise HTTPException(422, "Unknown field.")
        value, warning = None, None
        if body.action == "confirm":
            value = d.fields[body.field].candidate
            if value is None:
                raise HTTPException(422, "There is no value to confirm.")
        elif body.action == "correct":
            value = normalise(body.field, body.value)
            if value is None:
                raise HTTPException(422, "That value could not be read as this kind of field.")
            if body.field.endswith("gstin") and not re.fullmatch(r"[A-Z0-9]{15}", value):
                raise HTTPException(422, "A GSTIN has 15 letters and digits.")
            if body.field.endswith("gstin") and not check_gstin(value).checksum_ok:
                warning = "Saved, but the check digit of this GSTIN is wrong. Compare it with the page once more."
        row = {"doc_id": doc_id, "field": body.field, "action": body.action, "value": value, "warning": warning,
               "system_value": d.fields[body.field].candidate, "system_status": d.fields[body.field].status,
               "image_sha256": d.sha256, "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        p = runner.results / "reviews" / f"{split}.jsonl"
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "a") as f:
            f.write(json.dumps(row) + "\n")
        return row

    @app.get("/api/sets/{split}/documents/{doc_id}/export")
    def export(split: str, doc_id: str):
        """What an accounting system would receive. An open field has no value here, only a suggestion."""
        d, _ = one(split, doc_id)
        rv, out = reviews(split), {}
        for f in SCORED_FIELDS:
            fe, r = d.fields[f], rv.get((doc_id, f))
            if r:
                out[f] = {"value": r["value"], "decided_by": "person", "action": r["action"]}
            elif fe.status == ACCEPT:
                out[f] = {"value": fe.candidate, "decided_by": "satyapan", "risk": fe.risk}
            else:
                out[f] = {"value": None, "decided_by": None, "status": fe.status, "suggestion": fe.candidate,
                          "reasons": fe.reasons}
        return {"doc_id": doc_id, "image_sha256": d.sha256, "source": runner.expected_source,
                "complete": open_fields(d, rv) == 0, "fields": out}

    @app.get("/")
    def index():
        return FileResponse(STATIC / "landing.html")

    @app.get("/review")
    def review_page():
        return FileResponse(STATIC / "review.html")

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app


app = create_app()
