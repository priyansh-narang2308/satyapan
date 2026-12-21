# Playground experiment plan: v2 (re-planned from measured prices)

**v1 (200 calls × 5 credits) is superseded.** The prices it assumed were wrong. These were measured on this account:

| Surface | Measured | Evidence |
|---|---|---|
| Chat question | 20 credits | balance 1,000 → 980; `/api/auth/me` `credit_cost: 20` |
| Extract, 1-page document | 10 credits | balance 980 → 970; `page_cost: 10` |
| Workflow stage | 5 credits (reported, not measured) | `stage_cost: 5` |

v2 (`data/playground/registry_v2.json`, built by `python -m satyapan.playground.registry_v2`, seed 21) fits the 970 credits left.
Extract accepts several documents per run with one prompt, so Extract work is batched. Chat is used only for
behaviour that only free text shows: abstention wording, conflicts, arithmetic, instruction transcription.
Every document is from `dev`, and every expectation comes from generator truth before any call.

| Batch | Surface | Docs | Credits | Question |
|---|---|---:|---:|---|
| X1 schema KV | Extract | 24 (1 done) | 230 | Accuracy; null when missing; behaviour on occluded, wrong-type and blank pages |
| X2 injection | Extract | 6 | 60 | Are printed values returned despite instructions on the page? |
| X3 OCR 3.0 GSTIN | Extract | 10 | 100 | Character-exact GSTIN under handwriting, degradation and an invalid checksum |
| X4 OCR 3.0 words | Extract | 6 | 60 | Exact amount in words |
| X5 quality report | Extract | 6 | 60 | Does the self-report match the degradation and occlusion labels? |
| X6 table JSON | Extract | 8 | 80 | Row count; does the sum of amounts equal the taxable value? |
| X7 repeat | Extract | 5 | 50 | Byte-identical to X1? |
| P1 parse | Parse | 3 | 30 | Parse price and output formats |
| C0–C4 | Chat | 14 (1 done) | 260 | Abstention (occluded, missing, blank), words ≠ figures, arithmetic, instruction transcription |
| **Total** | | **82 reads** | **930** | 40 credits held in reserve |

Each run's raw output and server timestamps are read back from the Playground's run record. They are appended to
`data/playground/results.jsonl` with the balance before and after each run.
