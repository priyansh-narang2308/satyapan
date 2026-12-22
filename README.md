# Satyapan — zero silent errors for Patram 1.5 document reading

**Track 3, "Zero silent errors"** (Patram Innovision Hackathon by BharatGen).

> **Status (22 Dec):** validators, synthetic data generator, evidence graph, decision policy and evaluation runner are
> implemented and unit-tested. The open weights of Patram 1.5 have
> read a 20-document pilot of the development set. That pilot is for finding problems. **There is no coverage, risk or
> certification result yet.** See [docs/AUDIT.md](docs/AUDIT.md) for
> per-module status.

Satyapan reads GST tax invoices with **Patram 1.5**. Every field comes back as
`ACCEPT`, `SEND_FOR_REVIEW` or `ABSTAIN`, together with its evidence. The accept threshold is selected on a
calibration split, frozen, and certified once on a separate split with a document-level statistical bound.
Transfer is then checked on layouts the system never saw.

- Write-up (draft, two pages): [docs/WRITEUP.md](docs/WRITEUP.md) · [PDF](docs/WRITEUP.pdf)
- Research and decision: [docs/RESEARCH.md](docs/RESEARCH.md) · [docs/TRACK_COMPARISON.md](docs/TRACK_COMPARISON.md) · [docs/DECISION.md](docs/DECISION.md)
- Design: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) · Evaluation protocol (locked before model runs): [docs/EVALUATION_PROTOCOL.md](docs/EVALUATION_PROTOCOL.md) · Plan: [docs/PLAN.md](docs/PLAN.md)

## Review app
```bash
PYTHONPATH=src:. .venv/bin/python -m uvicorn app.server:app --port 8321
```
Open http://localhost:8321 for the introduction and http://localhost:8321/review for the review desk. The desk shows stored Patram reads, the checks behind each field, and records a person's
decision. It does not call the model, so it needs no GPU and cannot read a new upload. Test sets stay hidden until evaluated.

## Quick start (development)
```bash
uv venv .venv --python 3.12 && uv pip install --python .venv/bin/python -r requirements.txt
.venv/bin/python -m playwright install chromium
PYTHONPATH=src .venv/bin/python -m pytest -q
PYTHONPATH=src .venv/bin/python -m satyapan.datagen.build --split sample
```
All data is synthetic, or public under CC-BY-4.0. No real Aadhaar, PAN, bank or medical records are used.

## Public benchmark data
Receipts come from [CORD v2](https://huggingface.co/datasets/naver-clova-ix/cord-v2) by NAVER CLOVA (Park et al., 2019),
[CC-BY-4.0](https://creativecommons.org/licenses/by/4.0/). `data/manifests/cord_test.jsonl` holds three of its labels per
receipt, converted to our format. The images are not in this repository. Rebuild them (about 240 MB):

```bash
uv run --no-project --with pyarrow python scripts/build_cord.py test
```
