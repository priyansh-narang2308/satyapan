# Architecture

Updated 23 December 2026. This describes the code as it is. For the state of each module, see the [audit](AUDIT.md).

![Architecture in four layers. Reading by Patram, evidence and cross-checks in ordinary code, a decision by fixed rules, and three ways to use the result.](images/architecture.png)

Reading and deciding are separate steps. Patram's answers are stored with the page's hash, the prompt version and the model
revision. Every decision is computed from those stored answers, so it can be repeated without a GPU.

## From page to decision

![Workflow. The page is opened, questioned, read as a whole, then read field by field. Answers are compared and checked. Fields in doubt are read again, enlarged. Each field is then accepted, sent for review or left without a value.](images/workflow.png)

| Step | What happens | Patram calls |
|---|---|---:|
| R0, page questions | Title and document type, image quality, and any instructions printed on the page | 3 |
| R1, whole invoice | All fields and the line items as one JSON object | 1 |
| R2, field by field | Each of the eight fields and the amount in words, with an OCR 3.0 prompt | 9 |
| Compare and check | Answers are parsed, put in one format and compared. 11 checks run | 0 |
| R3, enlarged halves | Fields still in doubt, on the top and bottom of the page at twice the size | 2 per field |
| Decide | The fixed rules below | 0 |

R3 is skipped when a field has no value at all, or when Patram says the page is not a tax invoice. If only one half shows
the field, the other half's "not on the page" is ignored.

## Modules

| Module | Responsibility | Why it exists |
|---|---|---|
| `src/satyapan/patram/` | Versioned prompts, client for a Patram server, stored answers | Patram is the only reader. Stored answers make results repeatable |
| `src/satyapan/pipeline.py` | Runs the reads above and builds the evidence | One reading path for evaluation and for a person's own invoice |
| `src/satyapan/extract/` | Repairs JSON, recognises "I don't know", best guesses and unreadable-text tags | Model output is free text and can be malformed |
| `src/satyapan/validate/` | GSTIN structure and check digit, amounts, amounts in words, dates, tax rules | Evidence that does not depend on the model |
| `src/satyapan/decide/` | Evidence for each field, the checks and the decision rules | Turns answers into the three statuses |
| `src/satyapan/release.py` | The certification lock | Nothing is accepted before certification passes |
| `src/satyapan/check.py` | Command line for a person's own PNG, JPG or PDF page | Lets anyone try it on their documents |
| `src/satyapan/evaluate/` | Runner, baselines, versions with parts removed, statistics | Measures the system under rules set in advance |
| `src/satyapan/datagen/` | Synthetic invoices, image damage, manifests and their verification | Exact answers, and no real taxpayer data |
| `serving/patram_server.py` | Transformers inference in BF16, with token probabilities and image reuse | The official vLLM patch is not used |
| `scripts/kaggle_run.py` | Reads a set on Kaggle's two T4 GPUs | There is no local GPU |
| `app/` | Introduction page and review desk (FastAPI, plain JavaScript) | A person settles the open fields here |
| `deploy/` | Builds the review desk as static files for Hugging Face | An online version with stored answers |

## Decision rules

A field is `ACCEPT` only if **all** of these hold:

1. The title Patram transcribed is "TAX INVOICE" or "INVOICE", and Patram did not say the page is something else.
2. The field is one of five the page can confirm: supplier GSTIN, buyer GSTIN, taxable value, total tax or total amount.
3. At least two readings give the same value, and none gives a different one.
4. No reading said "I don't know" or found nothing, and the value is not just a best guess.
5. No check that involves the field failed, including checks that mainly concern another field.
6. If Patram found instructions printed on the page, at least three readings agree instead of two.
7. For an amount: at least one check on it passed, total tax equals CGST + SGST + IGST to the paisa, and the other two amounts
   meet rules 1 to 6 as well. The three amounts are accepted together or not at all.

Otherwise:

- `SEND_FOR_REVIEW`: there is a value or a best guess. The reviewer sees it with every reason that blocked it.
- `ABSTAIN`: no reading gave a value or a best guess.

A check that can't run, because one of its inputs is missing, counts as neither passed nor failed. It does not block a
field by itself. Rule 7 was added on 24 December, after the first certification.

**Which value is suggested.** The one most readings gave. For a GSTIN whose leading value fails its check digit, the single
reading that passes is suggested instead, unless a reading gave that number to the other party. The readings still disagree, so
the field still goes to a person.

**The earlier design.** The first policy combined hard gates with a logistic risk model and a threshold. On the calibration set
it could accept nothing. Its code remains and is still reported as `S_registered`, but it does not decide anything. The
[protocol](EVALUATION_PROTOCOL.md) records the change.

## What is locked

- **Acceptance.** `release.py` turns every `ACCEPT` into `SEND_FOR_REVIEW` until the system that is frozen now has passed on a
  certification set. The first attempt did not pass. The second did, on 27 December, so the lock is
  open for the rules frozen as `4cc14dc27033`. Changing them closes it again. The review desk and the command line share this lock.
- **Decision code.** `results/frozen.json` holds a hash of the eight files that turn answers into decisions. If one changes,
  the runner refuses to evaluate.
- **Model.** The runner refuses evidence that is not labelled with the pinned Patram revision.
- **Test sets.** Each certification set, held-out layouts, stress and CORD receipts can each be scored with one frozen configuration
  only. The app keeps them hidden until they have been scored.

## Security: a page is untrusted data

- **Decisions are ordinary code.** Patram's answers are parsed into typed fields. Text from a page can't change the rules.
- **Planted instructions are handled after reading, not by a prompt.** Patram's template rejects system messages, and the prompts
  do not tell it to ignore instructions. One question asks it to copy out any instructions it sees. If it finds some, rule 6
  applies. It can miss them: it reported 20 of 25 on the calibration set and 22 of 33 in the second certification. The other rules still apply to a page it misses.
- **The local app is closed by default.** It answers only at local addresses, serves only images listed in a manifest, has a
  strict content security policy and has no upload.
- **The online desk has no server of ours.** It is a set of static files with stored answers for synthetic invoices. Edits stay
  in the visitor's browser.
- **A person's own invoices stay out of the repository.** The command line keeps their answers in `~/.cache/satyapan/answers`.
  The page image goes only to the place they choose to run Patram.
- **Credentials** come from environment variables (`HF_TOKEN`, `PATRAM_URL`, `PATRAM_API_KEY`) or from the login files of the
  Kaggle and Hugging Face tools. `.env` is ignored by Git.

## Not built

- Upload of a new invoice in the review desk. The command line does this instead.
- Invoices with several pages. The command line reads one chosen page.
- Lookup of a GSTIN in the government registry.
- Matching against purchase orders or goods receipts, and a mode for general documents.
