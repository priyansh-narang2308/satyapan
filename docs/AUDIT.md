# Source Audit (21 Dec 2026, updated 22 Dec)

The repository is the source of truth. **Implemented** means code exists *and* tests exercise it.
**Unverified** means code exists, but it has not run against the open Patram weights. The weights have read a
20-document pilot of `dev` (22 Dec, Kaggle).

## Status by module
| Path | Status | Tests | Notes |
|---|---|---|---|
| `validate/gst.py` | **Implemented (v2)** | `test_validators.py` | GSTIN kinds (regular / TDS `D` / TCS `C` / non-standard). Structural validity is separate from registry verification (`registry_verified` is always `None`). Legacy codes 25 and 28 added. Rates are a plausibility signal only. Check digit is differentially tested against python-stdnum (5,000 random inputs) and two published examples. |
| `validate/amounts.py` | **Implemented (v2)** | `test_validators.py` | All money in `Decimal`. Indian-numbering words parser with paise; exact round-trips. |
| `datagen/invoice.py` | **Implemented (v2)** | `test_generator.py` | Decimal money with per-line tax rounding. Totals are proved consistent in tests. Every scenario's truth and expected status is tested. |
| `datagen/templates.py` | **Implemented** | `test_generator.py` (render) | 6 layouts. "Handwriting" uses macOS script fonts. **It is not real handwriting.** Fonts are OS-dependent, so images (not HTML) are the reproducible artefact. |
| `datagen/degrade.py` | Implemented | indirect | 7 degradations. Severity is not yet tied to a measured legibility level. |
| `datagen/build.py` | **Implemented (v2)** | `test_generator.py` | Stratified quotas for scenario and degradation. New `certify` split. Images are hashed into manifests. All splits have been generated. |
| `datagen/verify.py` | **Implemented** | `test_verify.py` | Recomputes ground truth from the line items, and checks hashes, quotas, duplicates and overlap between splits. Prints ids and counts only. |
| `evaluate/stats.py` | **Implemented (new)** | `test_stats.py` | One-sided and two-sided Clopper–Pearson, risk–coverage/AURC/E-AURC, threshold *selection*, document-clustered bootstrap, document-level *certification*. |
| `decide/evidence.py` | **Implemented (new)** | `test_decision.py` | Field-level evidence graph: observations (raw, normalised, operation, prompt id, page/region, abstention reason, best guess, logprobs, cache key) and checks. |
| `decide/checks.py` | **Implemented (new)** | `test_decision.py` | 12 deterministic checks. Each gates one primary field; the other fields involved only get a feature. |
| `decide/policy.py` | **Implemented (new)** | `test_decision.py` | Hard gates → logistic risk model → frozen τ. A best guess is never promoted to ACCEPT. With no calibrated model, the policy never ACCEPTs. |
| `extract/parse.py` | Implemented | `test_parse.py` | JSON repair and abstention parser. Handles the blur tags and refusals **seen in real Playground outputs**. The open weights use the same forms in the pilot. |
| `patram/client.py` | **Used in the pilot** | `test_client.py` | OpenAI-style client and response cache. Sends no system message, because Patram's template rejects one. |
| `patram/prompts.py` | **v1 used in the pilot** | none | Schema read, targeted reads and page probes. |
| `serving/patram_server.py`, `scripts/kaggle_run.py` | **Used in the pilot** | `scripts/check_reuse.py`, `results/reuse_check.json` | Transformers inference with token logprobs and image reuse, on Kaggle 2x T4. |
| `serving/modal_app.py`, `scripts/pilot.py` | **Written, GPU part not run** | none | The same inference on Modal, with a spending guard. |
| `pipeline.py` (R0 probes, R1 schema, R2 OCR 3.0 targeted, checks, R3 adaptive 2× crop re-read, decision) | **Used in the pilot** | `test_pipeline_plumbing.py` (stub client) | Wiring tested with a labelled test double; behaviour on the open weights seen on 20 dev documents only. |
| `playground/registry_v2.py` | **Implemented, mostly executed** | asserts in `__main__` | 910 of 1,000 credits used. One chat and the Parse probe were not run. v1 (`registry.py`) is superseded. |
| `evaluate/runner.py`, `scripts/run_evaluation.sh` | **Implemented, no real run** | `test_runner.py` (test double) | read → fit → evaluate, with hash checks, a provenance check and a once-only rule for test splits. |
| `evaluate/systems.py` (B0–B3, S, 5 ablations) | **Implemented, no real run** | `test_runner.py` (test double) | All systems share one stored evidence file. |
| `playground/analyse.py` | **Implemented** | `test_playground_analysis.py` | Scores the logged reads and replays them through the checks. |
| Splits `calib`, `certify`, `test_heldout`, `stress` | **Generated 22 Dec. `calib` is being read; the others are untouched** | `datagen/verify.py` passes | 300, 400, 250 and 140 documents. No document image or answer of these splits has been looked at. |
| `app/` landing page and review desk | **Implemented** | `test_app.py`, manual browser check | Shows stored evidence, records reviews, exports a result. **No upload:** reading a new document needs a live Patram server. |
| Results / metrics | **Pilot and Playground observations only** | `test_playground_analysis.py`, `test_runner.py` | 20 dev documents on the open weights (`results/pilot_dev.json`) and 87 Playground rows. **No coverage, risk or certification result exists.** |

## Corrections made to the documentation
1. Serving: earlier docs said "vLLM on Modal". The code is a **Transformers** server. Transformers returns per-token logprobs without Docker. It was planned for Modal and runs on Kaggle. The official vLLM patch is not used. ARCHITECTURE, RESEARCH and DECISION are updated.
2. Statistics: the v1 protocol took a guarantee from the same data used to choose τ. Fixed: τ is chosen on `calib` and certified once on an independent `certify` split, with a document-level bound. See EVALUATION_PROTOCOL v2.
3. GST: rates are no longer called "valid". Structural validity is no longer conflated with registration, and consistency checks are explicitly *not* ITC-eligibility decisions.
4. README "status" now lists only what is implemented and tested.

## Known gaps and risks still open
- For the open weights, native per-value confidence and multi-image syntax are **unverified**.
- Synthetic handwriting is font-based. Real handwriting data with a clear licence has not been found yet.
- Degradation severity is not calibrated to human legibility. Occlusion legibility is assumed from the overlay design and has not been verified by a human check.
- CORD receipts: loader, receipt reading, checks and scoring are built and tested (`test_receipts.py`). **Patram has not read any receipt yet**, so there is no result.
- DUDE was in the first plan and is dropped.
- A GSTIN misread that lands on another valid GSTIN passes the checksum (seen on dev-0136).
