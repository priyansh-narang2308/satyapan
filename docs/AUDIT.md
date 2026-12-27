# Source audit

First written 21 December 2026. Updated 27 December, after the second certification passed and the
stress test was scored.

The repository is the source of truth. **Tested** means automated tests cover the code. **Used** means it has also run on
answers from the pinned Patram weights. What is missing is stated in each row.

## Summary

| Question | Answer |
|---|---|
| Has the system run on the real model? | Yes: 20 pilot, 300 calibration, 800 certification and 140 stress invoices, and 120 receipts |
| Are the decision rules final? | Frozen as `4cc14dc27033`, before any invoice of the second certification was read. The first rules were `b94c1cb8bd1e` |
| Is there a certified error rate? | **Yes, for synthetic invoices in the four tested layouts.** Second attempt: 0 unsafe invoices in 400, an upper bound of 0.75% at 95% and 0.92% at 97.5%. The first attempt failed: 2 in 400, a bound of 1.57% |
| Has it been tested on unseen layouts, the stress set or real receipts? | Stress: yes, 0 unsafe in 140 documents. Real receipts: yes, and **it is not safe there**: 9 unsafe values among 163 accepted, on 8 of 100 receipts. Unseen layouts: yes, 1 unsafe value among 259 accepted on 250 invoices, but only 21% of values accepted |
| Has it been tested on real invoices? | No. The receipts are the only real documents |

## Reading

| Path | State | Tests | Notes |
|---|---|---|---|
| `patram/prompts.py` | Used, frozen at v1 | Indirect | Page questions, whole-invoice read, field reads |
| `patram/client.py` | Used | `test_client.py` | Sends no system message, because Patram's template rejects one |
| `pipeline.py` | Used | `test_pipeline_plumbing.py` | Tests use a labelled stand-in for the model |
| `extract/parse.py` | Used | `test_parse.py` | Covers the unreadable-text tags and refusals seen in real answers |
| `serving/patram_server.py`, `scripts/kaggle_run.py` | Used | `scripts/check_reuse.py`, `test_compare_reads.py` | Image reuse gave identical text on all 358 pilot answers and was 3.8 times faster (`results/reuse_check.json`) |
| `serving/modal_app.py`, `scripts/pilot.py` | **Never run on a GPU** | None | Kaggle is used instead |

## Evidence and decision

| Path | State | Tests | Notes |
|---|---|---|---|
| `validate/gst.py` | Used | `test_validators.py` | Check digit compared with python-stdnum on 5,000 random inputs. A valid structure is never presented as registration |
| `validate/amounts.py` | Used | `test_validators.py` | Decimal money, and a parser for Indian amounts in words |
| `decide/evidence.py` | Used | `test_decision.py` | Every reading is kept with its raw text, prompt, region and probabilities |
| `decide/checks.py` | Used | `test_decision.py` | 11 invoice checks |
| `decide/policy.py` | Used, frozen | `test_decision.py` | Fixed rules since 23 December, stricter for amounts since 24 December. The first risk-model policy is kept for comparison |
| `release.py` | In use, lock open since 27 December | `test_app.py`, `test_check.py` | Accepts nothing unless the rules frozen now have passed certification |
| `validate/receipts.py`, `patram/receipt_prompts.py` | Used on 20 practice and 100 test receipts | `test_receipts.py` | For the CORD benchmark. Prompts frozen as `rc1` on 26 December |

## Data and evaluation

| Path | State | Tests | Notes |
|---|---|---|---|
| `datagen/invoice.py`, `templates.py`, `build.py` | Used | `test_generator.py`, `test_render_browser.py` | Six layouts, exact quotas, hashed images |
| `datagen/degrade.py` | Used | Indirect | Seven kinds of damage. Severity has not been compared with what people can read |
| `datagen/verify.py` | Used | `test_verify.py` | Recomputes the answers and checks hashes, quotas and overlap between sets |
| `evaluate/runner.py` | Used. `certify`, `certify2`, `stress` and `cord_test` scored once each | `test_runner.py` | Refuses a wrong model label, changed decision code and a second configuration |
| `evaluate/systems.py` | Used | `test_runner.py` | Four baselines, Satyapan, five versions with a part removed or changed, and three baselines limited to the same fields |
| `evaluate/stats.py` | Used | `test_stats.py` | Exact bounds counted per invoice |
| `playground/` | Used | `test_playground_analysis.py` | Small early samples. They are not part of any evaluation set |

| Set | Size | Read by Patram | Scored |
|---|---:|---|---|
| Development | 150 | 20 (the pilot) | Pilot counts only |
| Calibration | 300 | 300 | Yes. The rules were chosen on it |
| Certification, first attempt | 400 | 400 | Once. Not passed |
| Certification, second attempt | 400 | 400 | Once. **Passed** |
| Held-out layouts | 250 | Yes | Yes, 1 unsafe value |
| Stress | 140 | 140 | Once |
| CORD receipts, practice | 100 | 20 | Counts only |
| CORD receipts, test | 100 | 100 | Once. 9 unsafe values |

## Use

| Path | State | Tests | Notes |
|---|---|---|---|
| `app/` | Works on stored answers | `test_app.py`, and a manual check in the browser | Records reviews and exports results. No upload |
| `check.py` | Works on stored answers | `test_check.py` | **Reading a new invoice with the real model has not been run yet** |
| `notebooks/check_your_invoice.ipynb` | **Not run on Kaggle yet** | None | Same model code, versions and prompts as the evaluation runs |
| `deploy/` | Online | `test_static_site.py` | The test checks that the static version answers like the app |

## Corrections made

1. **Statistics.** The first protocol chose a threshold and stated its guarantee on the same data. Certification now uses a
   separate set, once, and counts invoices rather than fields.
2. **Decision policy.** The registered risk model accepted none of the 2,400 calibration fields. Fixed rules replaced it before
   any certification invoice was read.
3. **Document type.** Patram called 7 of 12 calibration documents that were not tax invoices "tax invoices". The rules now use the
   title it transcribed.
4. **Serving.** Early notes said vLLM on Modal. The code is a Transformers server that runs on Kaggle.
5. **GST wording.** Rates are no longer called valid, and a consistent invoice is not described as eligible for tax credit.
6. **Architecture notes (23 December).** They described a prompt telling Patram to ignore instructions on the page, a second
   "injection-aware" read and a quantity times rate check. None of these exists in the code. The notes now describe what does.
7. **Rules after the first certification (24 December).** Both wrong values passed because another figure on the page hid them. The
   three amounts are now accepted only together, tax must equal its parts to the paisa, and an amount needs a passed check. The
   used set cannot be scored again with these rules; a new set was built.

## Known gaps

- The certified rate covers new invoices like the tested ones. It does not cover other layouts, languages or real scans.
- Caution has a cost: 401 correct values among 2,000 were held in the second certification. Under motion blur the stress test
  accepted 3 of 85 values.
- Receipts are not safe to accept automatically: 9 of 163 accepted values were unsafe. The rules that accept amounts only together and
  ask for a passed check name the three GST amounts, so they do not cover receipt fields.
- All invoices are synthetic and in English. The handwriting is drawn with fonts.
- A misread that happens to form a valid GSTIN passes the check digit. `dev-0136` prints an invalid GSTIN with an I, and in the
  Playground Patram read it as a 1, which makes it valid. On `test_heldout-0064` an O was read as a zero, and the value was accepted.
- Patram missed 5 of the 25 planted instructions on the calibration set, 3 of 33 in the first certification, 11 of 33 in the second and
  10 of 20 in the stress test. No value that one asked for was accepted.
- For an outside server set with `PATRAM_URL`, the client records the pinned revision but cannot verify what the server runs. The
  command line says so. Our own runs check the weights' hashes.
