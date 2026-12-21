# Satyapan — zero silent errors for Patram 1.5 document reading

**Track 3, "Zero silent errors"** (Patram Innovision Hackathon by BharatGen). Status: in development.

Satyapan reads GST tax invoices, and any document question, with **Patram 1.5**. Every field comes back as
`ACCEPT`, `SEND_FOR_REVIEW` or `ABSTAIN`, together with its evidence. The accept threshold is chosen on a
calibration split so that the accepted-error rate is statistically bounded. That bound is then checked on
document layouts the system never saw.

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
