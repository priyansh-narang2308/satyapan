# Satyapan — zero silent errors for Patram 1.5 document reading

**Track 3, "Zero silent errors"** (Patram Innovision Hackathon by BharatGen).

> **Status (21 Dec):** validators, synthetic data generator, statistics, evidence graph and decision policy are
> implemented and unit-tested (159 tests). **Patram inference has not run yet.** The repository is gated and access is pending.
> No model results exist yet. See [docs/AUDIT.md](docs/AUDIT.md) for exact per-module status.

Satyapan reads GST tax invoices, and any document question, with **Patram 1.5**. Every field comes back as
`ACCEPT`, `SEND_FOR_REVIEW` or `ABSTAIN`, together with its evidence. The accept threshold is selected on a
calibration split, frozen, and certified once on a separate split with a document-level statistical bound.
Transfer is then checked on layouts the system never saw.

- Research and decision: [docs/RESEARCH.md](docs/RESEARCH.md) · [docs/TRACK_COMPARISON.md](docs/TRACK_COMPARISON.md) · [docs/DECISION.md](docs/DECISION.md)
- Design: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) · Evaluation protocol (locked before model runs): [docs/EVALUATION_PROTOCOL.md](docs/EVALUATION_PROTOCOL.md) · Plan: [docs/PLAN.md](docs/PLAN.md)

## Quick start (development)
```bash
uv venv .venv --python 3.12 && uv pip install --python .venv/bin/python -r requirements.txt
.venv/bin/python -m playwright install chromium
PYTHONPATH=src .venv/bin/python -m pytest -q
PYTHONPATH=src .venv/bin/python -m satyapan.datagen.build --split sample
```
All data is synthetic, or public under CC-BY-4.0. No real Aadhaar, PAN, bank or medical records are used.
