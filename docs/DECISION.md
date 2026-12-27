# Track and product decision, 21 Dec 2026

> Written before Patram had been run. Updates are marked.

## Decision
**Track 3, "Zero silent errors". Product: Satyapan (सत्यापन, "verification"), a risk-controlled document
reader that returns every field as `ACCEPT`, `SEND_FOR_REVIEW` or `ABSTAIN`, with evidence.**

- **Primary domain:** GST tax invoices, read for input-tax-credit (ITC) bookkeeping by MSME accountants and CA firms.
- **Generic layer:** the same trust machinery is applied to arbitrary document questions. *Update 22 Dec: not built. DUDE was dropped; CORD receipts have their own checks. Update 27 Dec: scored, 9 unsafe values among 163 accepted, so the approach does not carry over to receipts as it is.*

## The technical innovation we own
**Redundancy-fused selective extraction with a statistically bounded accepted-error rate.**

1. A business document contains *redundant encodings* of the same facts:
   - The GSTIN check digit.
   - The PAN embedded in the GSTIN.
   - The state code against the place of supply, and therefore the IGST vs CGST+SGST rule.
   - CGST = SGST.
   - Taxable value × rate = tax.
   - Line items summing to totals.
   - The amount in words equalling the amount in figures.
2. Patram is asked to read the *same fact through independent channels*:
   - A full schema extraction.
   - OCR 3.0 targeted reads ("only the amount in words", "only the supplier GSTIN, character by character").
   - Re-reads of an upscaled crop.
3. Patram's own **abstention output** (`I don't know: <reason>. Best guess <x>`) is parsed into a reason category and a best guess. A best guess that independent redundancy confirms is *recovered* rather than discarded. This is our answer to the rubric's "clever ways around the model's limits".
4. Every signal is turned into a feature vector per field. A small calibrated model (logistic regression; the rubric rewards explainability, not size) estimates P(wrong).
5. The accept threshold is **selected** on a calibration split (`calib`), frozen, and then **certified once** on an independent 400-document `certify` split. The certified quantity is the document-level unsafe-automation rate, with a one-sided 95% Clopper–Pearson bound; 1% is claimed only if the bound supports it. Transfer is then measured on unseen layouts and adversarial documents (protocol v2).

## Why not the others
- **T1**: the no-code surface caps differentiation. It also depends on credits and Playground terms.
- **T2**: crowded, and a "clear finding" over strong baselines is uncertain in 7 days.
- **T4**: credible cost and quantisation numbers need many repeated GPU runs. A custom architecture may not quantise cleanly with standard tools, and user feedback cannot be manufactured.

## What could make it fail
| Risk | Mitigation |
|---|---|
| Patram access or serving is delayed (gated repo; vLLM 0.30 patch) | All non-model components are built first. A10G if L4 runs out of memory; vLLM patch as a speed option. Kaggle 2×T4 fallback. |
| Raw Patram is already ~100% accurate on clean synthetic invoices, so there is no visible gain | The stress set is designed to be hard: blur, low resolution, handwriting fonts, occlusion, near-miss digits, injected text. We also report on the public CORD and DUDE sets. |
| "Synthetic data is too easy" criticism | Template hold-out, 6+ layouts, real fonts, photographic degradations, CORD real receipts, DUDE real documents. Limits stated honestly. |
| Calibration does not transfer to judges' documents | The generic layer has conservative defaults (unknown doc type → REVIEW unless ≥2 independent reads agree). Transfer is measured on held-out templates and on CORD/DUDE. |
| Compute budget overrun | Response cache keyed by (image hash, prompt version, model revision, params). Cascade: targeted re-reads only for fields that are not already clearly safe. |

## Evidence that would change the decision
- If by 22 Dec 20:00 we cannot serve Patram on any GPU, fall back to **T1** (Playground) with concept 1b. This requires the user's Playground sign-in.
- If raw Patram already shows ≤0.5% error at ≥95% coverage on the hard stress set, so the trust layer adds nothing measurable, pivot the emphasis to the generic DocQA layer on DUDE, where abstention is hard.

## Decision log
| Date | Decision | Reason |
|---|---|---|
| 21 Dec | Track 3 / Satyapan | Abstention and targeted reads are the core mechanism; exact ground truth is available |
| 21 Dec | Modal (Transformers, L4/A10G) as primary inference, Kaggle as fallback; vLLM patch optional | Mac has 16 GB; HF Jobs unavailable; Modal authenticated |
| 21 Dec | Logistic regression + Clopper–Pearson threshold, not an LLM judge | Explainable, cheap, statistically defensible, reproducible |
| 21 Dec | Exclude FUNSD/SROIE/ChartQA | Licence ambiguity or GPL; not needed |
| 22 Dec | DUDE and the generic question layer dropped | Time goes to calibration and certification on invoices |
| 22 Dec | Kaggle 2x T4 used for all reads | Modal needs a payment method |
| 21 Dec (v2) | Protocol v2: separate `certify` split, document-level certification, clustered field-level intervals | v1 stated its guarantee on the same data used to choose τ (invalid) |
| 21 Dec (v2) | Best guesses are never promoted to ACCEPT, even when several reads agree | Directive; agreeing best guesses are not independent evidence |
