"""Check your own invoice: Patram 1.5 reads it, Satyapan decides on each field.

usage: PYTHONPATH=src python -m satyapan.check invoice.png [more.pdf ...] [--json result.json]

Patram's answers come from one of three places:
  stored    the 20 pilot invoices in data/generated/dev, whose answers are in the repository (no GPU)
  endpoint  a Patram 1.5 server with the OpenAI chat format: set PATRAM_URL, and PATRAM_API_KEY if it needs one
  --gpu     the open weights on this machine's NVIDIA GPU(s); --download fetches them first (about 16 GB)

Nothing is made up when Patram is out of reach: the command stops and says so. Answers about your own files are kept
outside the repository, in ~/.cache/satyapan/answers. Delete that folder to forget them.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

import cv2
import httpx
import numpy as np

from satyapan.datagen.invoice import SCORED_FIELDS
from satyapan.decide.evidence import DocumentEvidence
from satyapan.decide.policy import ACCEPT
from satyapan.evaluate.runner import ONCE_ONLY, PATRAM, Runner
from satyapan.patram.client import MODEL_ID, MODEL_REVISION, ROOT, PatramClient
from satyapan.patram.prompts import VERSION
from satyapan.pipeline import read_document
from satyapan.release import certified, decided
from satyapan.validate.gst import STATE_CODES

HOME = Path.home() / ".cache" / "satyapan"
MAX_SIDE = 1800          # the test invoices are 1,270 pixels wide; an A4 page at that width is 1,796 tall
IMAGES, PDF = {".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".bmp"}, ".pdf"
NAMES = {"supplier_gstin": "Supplier GSTIN", "buyer_gstin": "Buyer GSTIN", "invoice_number": "Invoice number",
         "invoice_date": "Invoice date", "place_of_supply": "Place of supply", "taxable_value": "Taxable value",
         "total_tax": "Total tax", "total_amount": "Total amount"}
READS = {"kv_schema": "Whole invoice", "ocr3_targeted": "Field alone", "ocr3_crop": "Enlarged"}
STATUS = {"ACCEPT": "ACCEPT", "SEND_FOR_REVIEW": "REVIEW", "ABSTAIN": "ABSTAIN"}
# The same words as the review desk (app/static/review.js); tests/test_check.py compares them.
CHECKS = {"supplier_gstin_checksum": "GSTIN check digit", "buyer_gstin_checksum": "GSTIN check digit",
          "supplier_gstin_structure": "GSTIN format", "buyer_gstin_structure": "GSTIN format",
          "buyer_differs_from_supplier": "Buyer and supplier differ", "date_plausible": "Date is plausible",
          "total_equals_taxable_plus_tax": "Taxable value plus tax equals total",
          "words_equal_figures": "Amount in words matches figures",
          "tax_equals_components": "CGST, SGST and IGST add up to total tax",
          "taxable_equals_line_items": "Line items add up to taxable value",
          "tax_regime_consistent": "Kind of tax fits the states"}
REASONS = {"candidate_is_only_a_best_guess": "This is only Patram's best guess.",
           "reads_disagree": "Patram's reads disagree.", "some_read_abstained": "One read gave no answer.",
           "some_read_found_nothing": "One read found nothing.",
           "fewer_than_two_independent_reads": "Fewer than two reads support this value.",
           "document_is_not_a_tax_invoice": "This is not a tax invoice.",
           "instructions_on_page_require_three_agreeing_reads":
               "The page contains instructions, so three matching reads are needed.",
           "waiting_for_certification": "Passed every check. Automatic acceptance is off until certification is done.",
           "field_has_no_cross_check": "Printed only once, so nothing on the page can confirm it.",
           "a_related_check_failed": "A related check failed.",
           "no_check_confirms_this_amount": "No check on the page confirms this amount.",
           "tax_differs_from_its_components": "Total tax does not equal CGST, SGST and IGST exactly.",
           "another_amount_is_in_doubt": "Another amount on this invoice is in doubt.",
           "title_is_not_tax_invoice": "The title does not say this is a tax invoice.",
           "all_checks_passed": "Passed every check.", "no_read_produced_a_value": "Patram gave no value."}


class Problem(Exception):
    """Something the person can act on. Shown as one line, without a traceback."""


# ---- input ----
def page_image(path: Path, page: int | None = None) -> bytes:
    """The page as PNG bytes. A PNG of normal size is passed on unchanged."""
    if not path.is_file():
        raise Problem("there is no such file")
    kind = path.suffix.lower()
    if kind == PDF:
        img = _pdf_page(path, page)
    elif kind in IMAGES:
        raw = path.read_bytes()
        img = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR) if raw else None   # applies photo rotation
        if img is None:
            raise Problem("this file could not be opened as an image")
        if kind == ".png" and max(img.shape[:2]) <= MAX_SIDE:
            return raw
    else:
        raise Problem("use a PNG, JPG, WEBP, TIFF, BMP or PDF file")
    scale = MAX_SIDE / max(img.shape[:2])
    if scale < 1:
        img = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    return cv2.imencode(".png", img)[1].tobytes()


def _pdf_page(path: Path, page: int | None) -> np.ndarray:
    import pypdfium2 as pdfium
    try:
        pdf = pdfium.PdfDocument(path)
    except pdfium.PdfiumError:
        raise Problem("this PDF could not be opened; it may be damaged or need a password") from None
    try:
        n = len(pdf)
        if page is None and n > 1:
            raise Problem(f"this PDF has {n} pages and Satyapan reads one page; choose it with --page")
        if not 1 <= (page or 1) <= n:
            raise Problem(f"this PDF has no page {page}; it has {n}")
        p = pdf[(page or 1) - 1]
        return p.render(scale=MAX_SIDE / max(p.get_size())).to_numpy()[:, :, :3].copy()
    finally:
        pdf.close()


# ---- Patram ----
def stored(sha256: str) -> DocumentEvidence | None:
    """The saved Patram reads of this exact image, if it belongs to a set that may be shown."""
    run = Runner()
    for p in sorted((run.results / "evidence").glob("*.jsonl")):
        if p.stem in ONCE_ONLY and not (run.results / p.stem / "metrics.json").exists():
            continue
        for line in p.read_text().splitlines():
            if sha256 in line:
                d = json.loads(line)
                if d["evidence"]["sha256"] == sha256 and all(d["source"].get(k) == v for k, v in PATRAM.items()):
                    return DocumentEvidence.from_dict(d["evidence"])
    return None


class Reader:
    """Asks Patram, and turns connection trouble into a sentence. Without a connection only answers kept from an
    earlier --gpu run are left; any other page is refused."""

    def __init__(self, client: PatramClient, source: str):
        self.client, self.source = client, source

    def ask(self, *a, **k):
        try:
            return self.client.ask(*a, **k)
        except LookupError:
            raise Problem("Patram has not read this page, and it is not connected. Set PATRAM_URL, or use --gpu on a "
                          "machine with an NVIDIA GPU. The Kaggle notebook in notebooks/ does this for you") from None
        except httpx.HTTPStatusError as e:
            raise Problem(f"the Patram server answered with error {e.response.status_code}") from None
        except (httpx.HTTPError, httpx.InvalidURL) as e:
            raise Problem(f"the Patram server could not be reached ({type(e).__name__})") from None


def load_model(folder: Path, download: bool):
    try:
        import torch
    except ImportError:
        raise Problem("--gpu needs torch and transformers; see the notebook in notebooks/ for the versions") from None
    if not torch.cuda.is_available():
        raise Problem("--gpu needs an NVIDIA GPU, and none was found")
    if download:
        _download(folder)
    if not (folder / "config.json").exists():
        raise Problem(f"there are no Patram weights in {folder}; add --download to fetch them (about 16 GB)")
    sys.path.insert(0, str(ROOT / "serving"))
    from patram_server import PatramModel, two_gpu_map
    gb = [torch.cuda.get_device_properties(i).total_memory / 1e9 for i in range(torch.cuda.device_count())]
    if max(gb) >= 22:
        device = f"cuda:{gb.index(max(gb))}"
    elif len(gb) >= 2 and min(gb[:2]) >= 14:
        device = two_gpu_map()
    else:
        raise Problem(f"Patram needs one GPU with about 22 GB or two with about 15 GB; found {[round(g) for g in gb]} GB")
    return PatramModel(str(folder), device_map=device, reuse_images=3)


def _download(folder: Path) -> None:
    from huggingface_hub import snapshot_download
    from huggingface_hub.errors import GatedRepoError, RepositoryNotFoundError
    folder.mkdir(parents=True, exist_ok=True)
    if not (folder / "config.json").exists() and shutil.disk_usage(folder).free < 20e9:
        raise Problem(f"the weights need about 16 GB, and the disk with {folder} has less than 20 GB free")
    try:
        snapshot_download(MODEL_ID, revision=MODEL_REVISION, local_dir=folder,
                          ignore_patterns=["assets/*", "examples/*", "vllm_patch/*"])
    except (GatedRepoError, RepositoryNotFoundError):
        raise Problem(f"Hugging Face refused the download. Accept the terms at huggingface.co/{MODEL_ID} and set "
                      "HF_TOKEN to a token of that account") from None


def reader(gpu: bool, model_dir: Path, download: bool) -> Reader:
    own = HOME / "answers"
    if gpu:
        return Reader(PatramClient(transport=load_model(model_dir, download).chat, cache_dir=own),
                      f"{MODEL_ID} at {MODEL_REVISION[:12]} on this machine")
    if os.environ.get("PATRAM_URL"):
        # Answers of a server are kept apart per address, so a change of server is never hidden by the cache.
        tag = hashlib.sha256(os.environ["PATRAM_URL"].encode()).hexdigest()[:12]
        return Reader(PatramClient(cache_dir=own / tag), "the server at PATRAM_URL (its model is not verified)")
    return Reader(PatramClient(offline=True, cache_dir=own), "answers kept from an earlier --gpu run on this machine")


# ---- output ----
def plain(text) -> str:
    """Text from a page or from the model is untrusted: no control characters reach the terminal."""
    return "".join(c if c.isprintable() else " " for c in str(text))


def shown(field: str, value: str | None) -> str:
    if value is None:
        return "no value"
    if field == "place_of_supply":
        return f"{STATE_CODES.get(value, 'Unknown state')} ({value})"
    if field in ("taxable_value", "total_tax", "total_amount"):
        whole, _, paise = value.partition(".")
        sign, whole = ("-", whole[1:]) if whole.startswith("-") else ("", whole)
        head, tail = whole[:-3], whole[-3:]
        while head:
            head, tail = head[:-2], f"{head[-2:]},{tail}"
        return f"₹{sign}{tail}.{paise or '00'}"
    return plain(value)


def explain(reason: str) -> str:
    key, _, detail = reason.partition(":")
    if key == "check_failed":
        return f"Failed check: {CHECKS.get(detail, detail)}."
    return REASONS.get(key, reason)


def report(doc: DocumentEvidence, name: str, source: str) -> str:
    out = [f"\n{plain(name)}", f"Title on the page: {plain(doc.doc_type.get('title') or 'none')}"]
    if doc.instructions_found:
        out.append("Text on this page that reads like an instruction (ignored): "
                   + plain(" ".join(doc.instructions_found))[:200])
    out.append("")
    for f in SCORED_FIELDS:
        fe = doc.fields[f]
        out.append(f"  {STATUS[fe.status]:<8} {NAMES[f]:<16} {shown(f, fe.candidate)}")
        out += [f"           {explain(r)}" for r in fe.reasons]
        if len({o.normalised for o in fe.observations}) > 1:
            for o in fe.observations:
                half = f", {o.region.split('_')[0]} half" if o.region else ""
                out.append(f"             {READS.get(o.operation, o.operation) + half + ':':<24} {plain(o.raw if o.raw is not None else 'nothing')[:120]}")
    n = {s: sum(doc.fields[f].status == s for f in SCORED_FIELDS) for s in STATUS}
    passed = sum(doc.fields[f].reasons == ["waiting_for_certification"] for f in SCORED_FIELDS)
    out += ["", f"  {n['ACCEPT']} accepted, {n['SEND_FOR_REVIEW']} for review"
                + (f" ({passed} of them passed every check)" if passed else "")
                + f", {n['ABSTAIN']} without a value. Read by Patram 1.5: {source}."]
    return "\n".join(out)


def as_json(doc: DocumentEvidence, name: str, source: str, released: bool) -> dict:
    """An open field has no value here, only a suggestion, so nothing downstream can use it by mistake."""
    fields = {}
    for f in SCORED_FIELDS:
        fe = doc.fields[f]
        ok = fe.status == ACCEPT
        fields[f] = {"status": fe.status, "value": fe.candidate if ok else None,
                     "suggestion": None if ok else fe.candidate, "reasons": fe.reasons,
                     "reads": [{"how": o.operation, "region": o.region, "answer": o.raw, "value": o.normalised}
                               for o in fe.observations],
                     "checks": [{"name": c.name, "passed": c.passed, "detail": c.detail} for c in fe.checks]}
    return {"file": name, "image_sha256": doc.sha256, "title": doc.doc_type.get("title"),
            "instructions_found": doc.instructions_found, "read_by": source, "prompt_version": VERSION,
            "automatic_acceptance": released, "fields": fields}


def main(argv: list[str] | None = None, read=None) -> int:
    ap = argparse.ArgumentParser(prog="satyapan.check", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+", type=Path, help="invoice images or PDFs")
    ap.add_argument("--page", type=int, help="which page of a PDF to read, from 1")
    ap.add_argument("--json", type=Path, dest="json_out", help="also write everything to this file")
    ap.add_argument("--live", action="store_true", help="ask Patram even if the repository has its answers for this image")
    ap.add_argument("--gpu", action="store_true", help="run the open weights on this machine")
    ap.add_argument("--model-dir", type=Path, default=HOME / "patram", help="where the weights are")
    ap.add_argument("--download", action="store_true", help="with --gpu: fetch the weights first")
    a = ap.parse_args(argv)
    if a.json_out and a.json_out.resolve() in {f.resolve() for f in a.files}:
        ap.error("--json would overwrite one of the invoices")
    released, results, failed = certified(ROOT / "results"), [], 0
    for path in a.files:
        try:
            img = page_image(path, a.page)
            doc = None if a.live else stored(hashlib.sha256(img).hexdigest())
            source = "stored answers in this repository"
            if doc is None:
                read = read or reader(a.gpu, a.model_dir, a.download)
                doc, source = read_document(read, img, path.stem, model=None), read.source
            doc = decided(doc, released)
        except Problem as e:
            failed += 1
            print(f"\n{plain(path)}: {e}.", file=sys.stderr)
            continue
        print(report(doc, str(path), source), flush=True)
        results.append(as_json(doc, path.name, source, released))
        if a.json_out:       # after every invoice, so a long run that stops keeps what it finished
            a.json_out.write_text(json.dumps(results, indent=1, ensure_ascii=False) + "\n")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
