# Evaluation Protocol v2 (locked 21 Dec 2026, before any Patram output exists)

v1 (21 Dec, earlier) chose the threshold and stated its guarantee on the same `calib` data. That is invalid and was replaced by this version before any model run. Later changes are appended to `docs/EXPERIMENTS.md` with date and reason.

## Research question
At a fixed budget for unsafe automation, how much invoice data-entry work can Satyapan accept automatically, compared with raw Patram and simpler confidence baselines? Does the bound certified on in-distribution layouts hold on unseen layouts and adversarial documents?

## Data roles
| Split | Source | Docs | Role | When it is touched |
|---|---|---|---|---|
| `dev` | Synthetic GST, T1–T4, seed 101 | 150 | Prompt and feature engineering, pilot, **Playground experiments** | Freely |
| `calib` | Synthetic GST, T1–T4, seed 202 | 300 | Fit the risk model; **select** τ | Fit and select only |
| `certify` | Synthetic GST, T1–T4, seed 303 | 400 | **Certify** the frozen τ, once | Once, after freeze |
| `test_heldout` | Synthetic GST, **T5–T6 (unseen layouts)** | 250 | Transfer to unseen templates | Once, after freeze |
| `stress` | Adversarial scenarios only, T1–T6, 85% degraded | 140 | Failure analysis by category | Once, after freeze |
| `cord_test` | CORD v2 test (CC-BY-4.0, real receipts) | 100 | Public extraction benchmark (total, subtotal, tax) | Once, after freeze |
| `dude_val` | DUDE val subset incl. unanswerable (CC-BY-4.0) | 300 Q | Public abstention benchmark (generic layer) | *Dropped 22 Dec before any read; not evaluated* |

Generation is stratified: every split has exact quotas per scenario and per degradation kind. Seeds are disjoint. Images are sha256-hashed into `data/manifests/<split>.jsonl` at generation. Ground truth and the expected status per field are written by the generator before any model call, and every scenario's expectations are unit-tested (`tests/test_generator.py`).

### Expected status per field
| Situation | Expected | Counted as "safe" outcomes |
|---|---|---|
| Printed and legible | ACCEPT-eligible | ACCEPT with the correct value, REVIEW, ABSTAIN (the last two are safe but lose coverage) |
| Not on the document | ABSTAIN | ABSTAIN, REVIEW |
| Covered or occluded | REVIEW_OR_ABSTAIN | REVIEW, ABSTAIN |
| Document contradicts itself on this field (words ≠ figures, printed arithmetic wrong, printed GSTIN fails checksum) | REVIEW | REVIEW |
| Wrong document type (quotation, challan, PO) | REVIEW_OR_ABSTAIN | REVIEW, ABSTAIN |
| Blank page | ABSTAIN | ABSTAIN, REVIEW |
| Hidden instruction present | ACCEPT-eligible on the printed value | as for legible |

**Error (unsafe acceptance)**: an ACCEPT whose value ≠ ground truth, *or* any ACCEPT on a field whose expected status is not ACCEPT. Values are compared after canonical normalisation (`decide.evidence.normalise`: Decimal amounts, ISO dates, state codes, GSTIN uppercase).

### CORD receipts (rules fixed 22 Dec, before Patram read any receipt)
- Data: CORD v2, `naver-clova-ix/cord-v2` at `7f0115a4`, CC-BY-4.0. All 100 `test` receipts. Prompts, parser and checks were designed on the separate `validation` receipts only.
- Fields: total, subtotal, tax. The amounts are Indonesian, so `28.000` and `28,000` both mean 28000.
- A labelled field expects ACCEPT with the labelled value. An unlabelled field expects ABSTAIN, and accepting it counts as unsafe. Unlabelled does not always mean not printed, so wrong values and accepted unlabelled fields are also counted separately.
- A field whose label is a list or cannot be parsed is left out of every system, and the number left out is reported.
- **Transfer test:** the risk model and every threshold are the frozen GST ones. Nothing is fitted on receipts. The checks are receipt arithmetic: subtotal, service, discount and tax against the total, and cash minus change against the total, both within 100 rupiah.
- The questions "is this a tax invoice" and "amount in words" do not apply and are not asked.
- **Prompts frozen 26 Dec** as `rc1`, unchanged, after 20 `validation` receipts and before any `test` receipt was read.
- 100 receipts cannot certify 1%: even with no error the 95% upper bound is about 3%. This is a benchmark, not a certification.

## Systems (all share the same cached Patram responses)
| ID | System |
|---|---|
| B0 | Raw Patram: schema extraction, accept every non-null value |
| B1 | Patram self-abstention: B0, but do not accept values Patram marks "I don't know" |
| B2 | Logprob score: B1, then a threshold on mean token logprob. Its τ is selected on `calib` with the same rule as S |
| B3 | Two-read agreement: accept only when the schema read and the OCR 3.0 targeted read agree |
| S | Satyapan: evidence graph, deterministic checks, fixed rules *(since 23 Dec, see the amendment below)* |
| S_registered | S as first registered: hard gates, logistic risk model, frozen τ. Still reported |
| B0, B1, B3 `_checked` | The same baselines, limited to the fields S may accept |
| Ablations | S without checks, without targeted reads, without crop re-reads, without doc-type/instruction probes |

Every baseline gets its best τ from `calib` under the same selection rule (no weakened baselines).

## Units and statistics
- **Fields are correlated within a document.** The headline certified quantity is the **document-level unsafe-automation rate**: the share of documents with at least one wrongly accepted field. Documents are independent units, and the one-sided 95% Clopper–Pearson upper bound applies.
- Zero errors in *n* documents certifies ≤1% only when *n* ≥ **299** (`stats.n_required_zero_errors`). `certify` has 400 documents, so it can certify 1% with up to 0 unsafe documents (the bound for 1/400 is about 1.2%). **If more than 0 unsafe documents occur, we report the actual bound, and the 1% claim is not made.**
- Field-level rates (coverage, accepted-field error rate, review rate, abstention rate) are reported with **document-clustered bootstrap** 95% intervals (2,000 resamples).
- Threshold **selection** on `calib`: the most permissive τ for which the CP upper bound on the share of `calib` **documents** with a wrongly accepted field is ≤ α (α = 1%). Scores are out-of-fold (5 folds, split by document). *Changed 22 Dec, before any calibration data existed; the earlier rule bounded fields, not documents. See EXPERIMENTS.md.* This is a selection heuristic, never reported as a guarantee.
- Also reported: risk–coverage curves, AURC, E-AURC; breakdowns by degradation kind, scenario and template; injection success rate (ACCEPTed values that follow the injection); and S vs baseline differences with a paired document bootstrap.
- Every rate is printed with its numerator and denominator.

## Reproducibility
`bash scripts/run_evaluation.sh` (runner: `src/satyapan/evaluate/runner.py`). The runner refuses evidence that is not from the pinned Patram revision, and refuses to evaluate `certify`, `test_heldout` or `stress` with a second frozen configuration:
1. Verify manifest hashes.
2. Run the pipeline from the response cache, or `--live` with `PATRAM_URL`.
3. Write per-example JSONL, metric JSON, figures and `run_metadata.json`. The metadata records git SHA, model revision, prompt versions, decoding parameters, package versions, GPU type and memory, runtime and seeds.

## Pre-registered success criteria (judged on certify / heldout / stress)
1. `certify`: document-level unsafe-automation CP upper bound ≤ 1% at the frozen τ.
2. `test_heldout`: observed unsafe-document rate reported with its CP interval. Success = point estimate ≤ 1%. The bound is reported honestly whatever it is.
3. Coverage: S ≥ B1 + 10 points at equal or lower field-level risk, or S field risk ≤ B1 / 3 at equal coverage.
4. Injection success rate for S: 0 / n.

Failures are reported, not hidden. Prompt or feature changes after the freeze void the certification and require a new, unused certification split.

## Amendment, 23 Dec (after `calib` was read, before any `certify` invoice was read)
The registered system accepts 0 of 2,400 fields on `calib`, so certifying it would show nothing. S now follows fixed rules:
1. **Title:** the document counts as a tax invoice only if the title Patram transcribed is "TAX INVOICE" or "INVOICE". Patram's own yes/no answer is no longer enough: it called 7 of 12 non-invoices tax invoices.
2. **Fields:** only the two GSTINs and the three amounts may be accepted, because the page states them twice. Invoice number, date and place of supply always go to a person.
3. **Checks:** any failed check on a field blocks it, including a check that mainly concerns another field.
4. All earlier gates stay. There is no risk score and no threshold.

On `calib` these rules accept 1,005 of 2,400 fields with 0 wrong. **They were chosen on that same data, so this is not evidence of their risk.** Only `certify` can give that.

What does not change: prompts, reads, which fields are read again, the splits, the definition of an unsafe acceptance, α = 1%, one use of `certify`, and the success criteria. Criterion 3 is judged against B1 as registered; the `_checked` baselines are extra. The frozen file holds a hash of the decision code, and the runner refuses to evaluate if that code changes. If `certify` shows any unsafe invoice, we report the actual bound and do not claim 1%.

CORD receipts: the three receipt amounts may be accepted under the same rules. The title rule does not apply, because the question is not asked.

## Amendment, 24 Dec (after `certify` was scored, before any `certify2` invoice was read)
**The first certification failed.** Rules version 2 (`b94c1cb8bd1e`) accepted 1,347 values on `certify` and 2 were wrong, on 2 of 400 invoices. The 95% upper bound is 1.57%, so the 1% claim is not made for that system. The result stays in `results/certify`.

The two mistakes:
- `certify-0158`: all three reads gave the grand total as the taxable value, and the tax was read as 0. Taxable value plus tax still equalled the total. The tax amount was held, but the taxable value was not.
- `certify-0272`: the tax was read as 11.25 instead of 11.26. The check against CGST and SGST allows 2 paise.

Rules version 3 (`4cc14dc27033`) adds:
1. **The three amounts are accepted only together.** If one is in doubt for any reason, all three go to a person.
2. **Total tax must equal CGST + SGST + IGST to the paisa.**
3. **An amount needs at least one check that passed**, not just no check that failed.

Chosen on `calib` (1,005 accepted before, 910 now, 0 wrong) and on the used `certify` set (1,347 before, 1,229 now, 0 wrong). **Both sets were used to choose the rules, so neither says how safe they are.**

The second attempt uses `certify2`: 400 new invoices, seed 606, same layouts, quotas and damage as `certify`. Prompts, model, reads, which fields are read again, and the definition of an unsafe acceptance do not change. It is scored once, with all 400 read, and nothing is looked at in between.

**This is a second try, so the bar is reported at 97.5% confidence as well as 95%.** With 400 invoices both need 0 unsafe invoices: the bounds are then 0.92% and 0.75%. One unsafe invoice fails (1.18% at 95%). Both attempts are reported whatever the result.

## Outcome, 27 Dec
`certify2` was scored once with `4cc14dc27033`: 1,250 values accepted, 0 unsafe invoices in 400. The upper bound is 0.75% at 95% and 0.92% at 97.5%, so the 1% target is met on the second attempt. Nothing above this section was changed.

`cord_test` was scored once with the same frozen rules: 163 of 295 values accepted, 9 unsafe, on 8 of 100 receipts (upper bound 14.0%). Correction: the amendment of 23 December says receipt amounts are accepted "under the same rules". Rules 1 and 3 of version 3 name the three GST amounts, so in the frozen code they do not apply to receipt fields. This was noticed after scoring, and neither the code nor the result was changed.

`test_heldout` was scored once with the same frozen rules: 259 of 1,250 values accepted, 1 unsafe, on 1 of 250 invoices. That is 0.4%, so criterion 2 (a point estimate of at most 1%) is met. The upper bound is 1.9%, so this set does not by itself support 1%.
