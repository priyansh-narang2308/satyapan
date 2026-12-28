# Satyapan: zero silent errors on GST invoices

Satyapan (सत्यापन, "verification") reads GST invoices with
[Patram 1.5](https://huggingface.co/bharatgenai/Patram1.5-7B) and decides, field by field, whether the value can be
trusted. It reads each field more than once, checks the values against each other, and sends anything it can't back up
to a person, with the reason.

Built for the Patram Innovision Hackathon by BharatGen, Track 3, "Zero silent errors".

**Final result:** on 400 new synthetic invoices, scored once with frozen rules, Satyapan accepted 1,250 of 2,000 values and
none were unsafe. One Patram answer alone accepted 1,905, of which 300 were unsafe. [All results](#results), including where
it fails.

[Online review desk](https://priyansh2308-satyapan.static.hf.space) |
[Demo film](https://youtu.be/Z4pcFGWHEAY) |
[Pitch deck](presentation/SATYAPAN_PITCH_DECK.pdf) |
[Write-up](docs/WRITEUP.pdf) |
[Evaluation protocol](docs/EVALUATION_PROTOCOL.md)

![The review desk. A blurred invoice is on the left. On the right, Patram's three answers for the total disagree, and two checks have failed.](presentation/assets/screenshots/review_desk_blurred_invoice.png)

## Contents

1. [The problem](#the-problem)
2. [Status](#status)
3. [How it works](#how-it-works)
4. [Architecture](#architecture)
5. [Results](#results)
6. [Quick start](#quick-start)
7. [Check your own invoice](#check-your-own-invoice)
8. [Evaluation](#evaluation)
9. [Repository layout](#repository-layout)
10. [Security and privacy](#security-and-privacy)
11. [Known limits](#known-limits)
12. [Data and licence](#data-and-licence)

## The problem

Small businesses type purchase invoices into their books to claim input tax credit. One wrong character in a GSTIN, or one
wrong digit in a total, can put a claim against the wrong supplier or for the wrong amount. A document model can do the
typing, but its mistakes look exactly like its correct answers. If a person must recheck every field to find the few wrong
ones, little work is saved.

Satyapan gives each field one of three answers:

| Decision | Meaning |
|---|---|
| `ACCEPT` | The value is backed up by the page itself, and nothing contradicts it |
| `SEND_FOR_REVIEW` | There is a value, and a stated reason to have a person look at it |
| `ABSTAIN` | No reliable value could be read |

It covers eight fields: supplier GSTIN, buyer GSTIN, invoice number, invoice date, place of supply, taxable value, total
tax and total amount.

### An example

On one synthetic pilot invoice, Patram gave three answers for the buyer's GSTIN:

| Reading | Answer | Check digit |
|---|---|---|
| Whole invoice | `07BVOPI5665M1ZT` | Passes |
| Field alone | `07BV0PI5665M1ZT` | Fails |
| Enlarged top half | `07BV0PI5665M1ZT` | Fails |

Two of the three turned the letter O into a zero, so a majority vote picks the wrong one. Satyapan suggests the answer whose
check digit passes, and still asks a person because the answers disagree.

The same invoice prints ₹76,700.00 in figures but "Twenty Six Thousand Seven Hundred" in words. Patram read the figures
correctly every time. The invoice contradicts itself, so only a person can settle it.

## Status

As of 27 December 2026:

| Part | State |
|---|---|
| Reading, checks, decision rules, review desk, command line | Built and tested |
| Pilot (20 invoices) and calibration (300 invoices) | Done |
| First certification (400 unseen invoices) | **Not passed.** 2 invoices had a wrong accepted value. The limit was 0 |
| Decision rules | Made stricter after that, and frozen again as `4cc14dc27033` |
| Second certification (400 new invoices) | **Passed.** 1,250 values accepted, 0 unsafe |
| Stress set (140 difficult documents) | Done. 265 values accepted, 0 unsafe |
| Real receipts (100, a public dataset) | Done. 163 values accepted, **9 unsafe**. Not safe for receipts |
| Two unseen layouts (250 invoices) | Done. 259 of 1,250 values accepted, **1 unsafe**. It holds back most values |

**The 1% target is met for invoices like the ones tested.** With 95% confidence, at most 0.75% of them contain a wrongly
accepted value (0.92% at 97.5%, reported because this was the second attempt). This holds for synthetic invoices in the same four
layouts. It says nothing yet about real scanned invoices. The review desk and the command line can now accept values
automatically, because they follow this result.

## How it works

![Workflow. The page is opened, questioned, read as a whole, then read field by field. Answers are compared and checked. Fields in doubt are read again, enlarged. Each field is then accepted, sent for review or left without a value.](docs/images/workflow.png)

Patram does all the reading. Pink, yellow and blue mark the same three readings in the review desk. On the 300 calibration
invoices, it took 16 questions and two minutes per invoice on average, on two T4 GPUs.

### The decision

Each field goes through the same fixed questions. There is no confidence score and no threshold to tune.

![Decision flow. A field needs a value, a page titled as an invoice, a way for the page to confirm it, two agreeing answers without doubt, and no failed check. Otherwise it is sent for review or left without a value.](docs/images/decision.png)

### The checks

An invoice states many facts in more than one way, which makes a misread visible. The 11 checks are ordinary code and make
no model calls.

| Check | Main field |
|---|---|
| Check digit is valid (one per GSTIN) | Supplier GSTIN, buyer GSTIN |
| Length, state code and structure are valid (one per GSTIN) | Supplier GSTIN, buyer GSTIN |
| Buyer and supplier are different | Buyer GSTIN |
| Line items add up to the taxable value | Taxable value |
| CGST, SGST and IGST add up to the total tax | Total tax |
| Tax split fits the states: CGST and SGST within a state, IGST between states | Total tax |
| Taxable value plus tax equals the total | Total amount |
| Amount in words matches the figures | Total amount |
| Date is real and falls between 2017 and 2030 | Invoice date |

Invoice number, date and place of supply always go to a person, because nothing on the page can confirm them. A valid
GSTIN means the number is well formed. It is not looked up in the government registry.

The first certification added three rules. The three amounts are accepted only together, so one doubtful amount holds all
three. Total tax must equal its parts to the paisa. And an amount needs at least one check that passed, not only an absence
of failures.

## Architecture

![Architecture in four layers. Reading by Patram, evidence and cross-checks in ordinary code, a decision by fixed rules, and three ways to use the result.](docs/images/architecture.png)

| Layer | Responsibility | Code |
|---|---|---|
| Reading | Versioned prompts, model client, stored answers | [`patram/`](src/satyapan/patram), [`pipeline.py`](src/satyapan/pipeline.py), [`serving/`](serving) |
| Evidence | Parsing, normalising, GST rules and arithmetic | [`extract/`](src/satyapan/extract), [`validate/`](src/satyapan/validate), [`decide/checks.py`](src/satyapan/decide/checks.py) |
| Decision | Fixed rules, and the lock that holds until certification passes | [`decide/policy.py`](src/satyapan/decide/policy.py), [`release.py`](src/satyapan/release.py) |
| Use | Review desk, command line, evaluation | [`app/`](app), [`check.py`](src/satyapan/check.py), [`evaluate/`](src/satyapan/evaluate) |

Design choices that matter most:

- **Patram is never asked whether its numbers agree.** We tested this on 8 development invoices. It copied the total and the
  amount in words exactly on all 8, then said they matched on all 8. On 4 they do not. The arithmetic is done in code.
- **Doubt counts as evidence.** "I don't know", best guesses and unreadable-text tags are kept. A best guess is shown to the
  reviewer and never accepted.
- **One page image, many questions.** The image is processed once and reused. On all 358 pilot answers the text was
  identical to separate calls, and reading was 3.8 times faster.
- **One pinned model.** Every result uses revision `02bef1fe` with greedy decoding. The evaluation
  refuses answers from any other revision.

More detail is in the [architecture notes](docs/ARCHITECTURE.md).

### Patram abilities the pipeline does not use

A small study on 8 development invoices, 7 questions each. It is too small for rates, and nothing in it can lead to an ACCEPT.

| Question | Result |
|---|---|
| Copy the line-item table | The taxable amount of all 27 rows was right |
| Are these two images the same invoice? | Right on 8 of 8, four pairs at reduced size |
| Turn the page into Markdown | 35 of 40 checked values present exactly |
| Hide the GSTINs except the last four characters | All 16 hidden, but only 4 kept exactly the last four |
| What is the vehicle number? (none is printed) | Never invented one: 2 clear explanations, 6 answers of `null` |
| Do the words match the figures? | Said yes 8 times, right 4 times |
| By how much do they differ? | Said 0 every time, right 4 times |

The answers are in [results/deep](results/deep), and the questions in [deep.py](src/satyapan/deep.py).

## Results

Every final test in one table. All were read by the same Patram revision, with prompts and rules frozen beforehand. A value is
unsafe if it is wrong, or if the document needed a person to decide it.

| Set | Documents | One Patram answer: accepted / unsafe | Satyapan: accepted / unsafe | Documents with an unsafe value, 95% upper bound |
|---|---:|---:|---:|---:|
| **Second certification** | 400 | 1,905 / 300 | **1,250 / 0** | **0.75%** |
| Stress test | 140 | 637 / 166 | 265 / 0 | 2.1% |
| Two unseen layouts | 250 | 1,189 / 209 | 259 / 1 | 1.9% |
| Real receipts | 100 | 241 / 54 | 163 / 9 | 14% |
| First certification, earlier rules | 400 | 1,906 / 330 | 1,347 / 2 | 1.57% |

Only the second certification meets the 1% target. On the 300 calibration invoices Satyapan accepted 910 of 1,500 values with
none unsafe, but the rules were chosen on that set, so it is not evidence.

![Bar chart of the second certification. One Patram answer accepts 1,905 values, 300 unsafe. Two agreeing answers accept 1,695, 207 unsafe. Satyapan without checks accepts 1,354, 56 unsafe. Satyapan accepts 1,250, none unsafe.](docs/images/results.png)

### Second certification: 400 new invoices, passed

The rules were frozen before Patram read any of these invoices, and the set was scored once. A value is unsafe if it is wrong,
or if the invoice needed a person, for example because its own figures contradict each other.

| System | Values accepted, of 2,000 | Unsafe | Invoices affected, of 400 |
|---|---:|---:|---:|
| One Patram answer, respecting "I don't know" | 1,905 | 300 | 177 |
| Two answers agree | 1,695 | 207 | 135 |
| Satyapan without the cross-checks | 1,354 | 56 | 54 |
| **Satyapan** | **1,250** | **0** | **0** |

The comparison covers the five fields Satyapan may accept. No affected invoice in 400 gives an upper bound of 0.75% at 95%
confidence and 0.92% at 97.5%. The cost of caution: 401 correct values among the 2,000 were not accepted. Taking Patram's 1,250
most confident answers instead would have let 142 unsafe values through.

![The trade-off. Trusting Patram's most confident answers first, unsafe values climb steadily to 300 at 95% accepted. Two agreeing answers reach 85% with 207 unsafe. Satyapan stops at 63% with none.](docs/images/tradeoff.png)

**How much is automated.** Satyapan accepted 63% of the values in those five fields. Invoice number, date and place of supply
always go to a person, because nothing on the page can confirm them. Counting all eight fields, it accepted 1,250 of 3,200
values, or 39%.

### Stress test: 140 difficult documents

Every document is a difficult case, 85% have image damage, and a third use the two layouts that were never used for the rules.

| System | Values accepted, of 700 | Unsafe | Documents affected, of 140 |
|---|---:|---:|---:|
| One Patram answer, respecting "I don't know" | 637 | 166 | 87 |
| Two answers agree | 500 | 89 | 63 |
| Satyapan without the cross-checks | 319 | 17 | 17 |
| **Satyapan** | **265** | **0** | **0** |

Under stress the system gives up coverage, not safety: it accepted 38% of the values, against 63% in the certification. On
motion-blurred pages it accepted 3 of 85. The set is too small to support 1%: its 95% upper bound is 2.1% of documents.

### Two unseen layouts: careful, but it accepts little

250 invoices in two designs that were never used for the prompts or rules, scored once.

| System | Values accepted, of 1,250 | Unsafe | Invoices affected, of 250 |
|---|---:|---:|---:|
| One Patram answer, respecting "I don't know" | 1,189 | 209 | 133 |
| Two answers agree | 876 | 100 | 71 |
| Satyapan without the cross-checks | 440 | 17 | 17 |
| **Satyapan** | **259** | **1** | **1** |

One invoice in 250 is 0.4%, within the 1% we set beforehand for this test. The 95% upper bound is 1.9%, so this set alone
does not prove 1%.

- **The unsafe value.** The invoice prints an invalid GSTIN with the letter O. Patram read it as a zero, which happens to make
  the check digit valid.
- **The cost.** It accepted 21% of the values, against 63% in the certification, and held 745 correct ones. The main reason:
  both layouts print the seller's name above a small "TAX INVOICE". On 94 of 240 real tax invoices Patram did not give that
  title, usually giving the seller's name, and Satyapan accepts nothing on a page it cannot confirm is an invoice.

### Real receipts: where it stops being safe

We ran the GST rules, unchanged, on 100 photographed Indonesian receipts: 295 values, scored once.

| System | Accepted | Unsafe | Receipts with an unsafe value |
|---|---:|---:|---:|
| One Patram answer, respecting "I don't know" | 241 | 54 | 43 |
| Two answers agree | 185 | 17 | 14 |
| Satyapan without the cross-checks | 172 | 11 | 9 |
| **Satyapan** | **163** | **9** | **8** |

It is safer than Patram alone, but far from 1%: the 95% upper bound is 14% of receipts. We looked at all nine:

- **Two are plainly wrong.** On one receipt Patram read the cash paid as the total and the change as a service charge, so the
  sum still balanced. On the other it gave a service charge as the tax.
- **Four are subtotals that the receipt does not print.** Patram gave the total instead.
- **Two are cash amounts given as the total,** on receipts with no line called total.
- **One is a printed total, read correctly,** that the dataset does not label. Our rules, fixed beforehand, count it as unsafe.

A receipt repeats less than a GST invoice, so there is less to check. The two strictest rules, that amounts are accepted only
together and that an amount needs a passed check, are also written for the three GST amounts and do not cover receipts. We
have not changed the rules after seeing this. **Satyapan should not accept values on receipts automatically.**

### First certification: 400 unseen invoices, not passed

With the earlier rules, Satyapan accepted 1,347 of 2,000 values and 2 were wrong, on 2 invoices. One Patram answer accepted
1,906 with 330 unsafe. Two affected invoices in 400 give a 95% upper bound of 1.57%, so we did not claim 1%.

| Invoice | What happened |
|---|---|
| `certify-0158`, tilted page | All three answers gave the grand total as the taxable value, and the tax was read as 0. The sum still added up. The tax was held for a person, but the taxable value was accepted |
| `certify-0272`, motion blur | The tax was read as 11.25 instead of 11.26. The check against CGST and SGST allowed 2 paise |

The stricter rules target both. They were chosen on the calibration set and this used set, so only the 400 new invoices above
count as evidence for them.

The first design used a statistical risk model. On calibration it could accept nothing, so it was replaced by these rules
before any certification invoice was read. The [protocol](docs/EVALUATION_PROTOCOL.md) records every change.

## Quick start

**Online, nothing to install:** open the [review desk](https://priyansh2308-satyapan.static.hf.space). It shows the stored
Patram answers for 1,110 synthetic invoices: the certification, stress and new-layout tests, calibration and the pilot.
Turn on the answer key to compare each value with the truth. Your edits stay in your browser. It does not run the model, so
it can't read a new invoice.

**On your computer:** you need Python 3.12 and [uv](https://docs.astral.sh/uv/), but no GPU and no model download.

```bash
git clone https://github.com/priyansh-narang2308/satyapan.git
cd satyapan
uv venv .venv --python 3.12
uv pip install --python .venv/bin/python -r requirements.txt
PYTHONPATH=src:. .venv/bin/python -m uvicorn app.server:app --port 8321
```

Open http://localhost:8321 for the introduction and http://localhost:8321/review for the review desk. The repository holds
the images of the 20 pilot invoices and the 8 used in the small study; the online desk has the images of every set it shows.

## Check your own invoice

Try the command on a pilot invoice first. It uses stored answers, so it needs no GPU:

```bash
PYTHONPATH=src .venv/bin/python -m satyapan.check data/generated/dev/images/dev-0000.png
```

It prints each field with its decision, the reason, and Patram's answers where they differ. Shortened:

```text
  REVIEW   Buyer GSTIN      07BVOPI5665M1ZT
           Patram's reads disagree.
             Whole invoice:           07BVOPI5665M1ZT
             Field alone:             07BV0PI5665M1ZT
             Enlarged, top half:      07BV0PI5665M1ZT
  REVIEW   Total amount     ₹76,700.00
           Failed check: Amount in words matches figures.
```

`--json result.json` saves everything. A new PNG, JPG or PDF needs Patram itself, in one of these places:

| Where Patram runs | How |
|---|---|
| Kaggle's free GPUs | Open [notebooks/check_your_invoice.ipynb](notebooks/check_your_invoice.ipynb) in Kaggle and follow its three steps |
| Your NVIDIA GPU (one with about 22 GB, or two with 15 GB) | Add `--gpu --download`, with `HF_TOKEN` set for an account that has access to the weights. Install the package versions from the notebook first |
| A Patram 1.5 server with the OpenAI chat format | Set `PATRAM_URL`, and `PATRAM_API_KEY` if it needs one |

If Patram can't be reached, the command says so and gives no result. It reads one page per file and scales large images
down to 1,800 pixels.

**The live GPU path of this command has not been run yet.** It uses the same model code, versions and prompts as our Kaggle
evaluation runs, which have.

## Evaluation

![Evaluation plan. Development and calibration sets shape the rules, which are then frozen. Each certification set, the held-out layouts, the stress set and the real receipts are scored once.](docs/images/evaluation.png)

| Set | Size | Used for | State |
|---|---:|---|---|
| Development | 150 | Prompts and rules. The pilot used 20 | Done |
| Calibration | 300 | Choosing the rules | Done |
| Certification, first attempt | 400 | One test of the first frozen rules | Done, not passed |
| Certification, second attempt | 400 | One test of the stricter rules | Done, **passed** |
| Held-out layouts | 250 | Two layouts absent from the sets above | Done, 1 unsafe value |
| Stress | 140 | Difficult cases, 85% with image damage | Done |
| CORD receipts | 100 | Real receipts from a public dataset | Done, 9 unsafe values |

- **What is counted.** Invoices with at least one wrongly accepted field, because errors on one page are related.
- **What would prove 1%.** A one-sided 95% upper bound of 1% needs at least 299 invoices with no such error. Each
  certification set has 400, and one unsafe invoice is enough to miss the target. We then report the bound we got.
- **What keeps it honest.** The runner refuses to score if the decision code changes after the freeze. It also refuses to
  score a certification, held-out, stress or receipt set with a second frozen configuration.

### Reproduce the numbers

After the installation above, all of these work from stored Patram answers and need no GPU.

```bash
.venv/bin/python -m playwright install chromium                  # some tests need a browser
PYTHONPATH=src:. .venv/bin/python -m pytest -q tests             # all tests
PYTHONPATH=src:. .venv/bin/python presentation/metrics.py        # calibration, every scored set
PYTHONPATH=src .venv/bin/python scripts/build_site_data.py       # landing page data
bash scripts/run_evaluation.sh                                   # full evaluation
```

The last command repeats the calibration step and scores every set again with the frozen rules. To repeat the scoring of the first one, check out commit `ae295c6`, which holds the
rules it was judged with, and run `PYTHONPATH=src .venv/bin/python -m satyapan.evaluate.runner evaluate --split certify`. To read invoices with the model yourself, see [scripts/kaggle_run.py](scripts/kaggle_run.py).

## Repository layout

```text
satyapan/
|-- src/satyapan/       The system: reading, evidence, decision, evaluation, invoice generator
|-- app/                Review desk and introduction page (FastAPI, plain JavaScript)
|-- serving/            Patram inference server
|-- notebooks/          Kaggle notebook for your own invoice
|-- scripts/            Evaluation, Kaggle runs and data preparation
|-- deploy/             Builds the online review desk
|-- data/               Answer keys and image hashes for every set, and the 20 pilot images
|-- results/            Stored Patram answers, evidence and the frozen configuration
|-- tests/              Automated tests
|-- docs/               Protocol, experiment log, write-up and diagrams
|-- presentation/       Pitch deck and speaker notes
`-- demo/               Demo film and its sources
```

| Document | What it holds |
|---|---|
| [Write-up](docs/WRITEUP.pdf) | Two-page illustrated summary: problem, approach, results and failures. [Longer text version](docs/WRITEUP.md) |
| [Evaluation protocol](docs/EVALUATION_PROTOCOL.md) | Sets, statistics, success criteria and dated changes |
| [Experiment log](docs/EXPERIMENTS.md) | Every run, bug and decision |
| [Audit](docs/AUDIT.md) | State of each module |
| [Research](docs/RESEARCH.md) and [decision](docs/DECISION.md) | First-day notes, kept as written apart from marked updates |

## Security and privacy

- **Document text is data.** Patram's answers are parsed into typed fields, and the rules never follow text from the page.
  If Patram finds instructions printed on the page, a field needs three agreeing answers instead of two.
- **Your invoices stay out of the repository.** Answers about your own files are kept in `~/.cache/satyapan/answers`. The page
  image goes only to the place you choose to run Patram.
- **The app is closed by default.** It answers only at local addresses, serves only listed images and has no upload.
- **No secrets in the code.** Tokens come from environment variables. See [.env.example](.env.example).

## Known limits

- **Synthetic, English invoices only so far.** It has not been tested on real scanned invoices.
- **GSTINs are Patram's weak field.** In the pilot they made up 21 of 30 wrong readings, usually one swapped, dropped or added
  character.
- **Some errors pass every check.** In a small Playground sample with one reading per field, the checks caught 13 of 20 wrong
  values. The others included plausible invented values on a badly blurred page.
- **A misread can still add up.** That is how both mistakes in the first certification got through. The stricter rules target
  them, and none got through in the second, but a rarer case may still exist.
- **A check digit can be fooled.** One invoice prints an invalid GSTIN with an I. Patram read it as a 1, which happens to make
  it valid. The one unsafe value on the unseen layouts came from the same thing, with an O read as a zero.
- **Planted instructions can go unnoticed.** Patram reported 30 of 33 in the first certification, 22 of 33 in the
  second, 10 of 20 in the stress test and 17 of 21 on the unseen layouts. Satyapan accepted no value that a planted instruction asked for.
- **Badly blurred pages still need a person.** On motion-blurred pages it accepted 31 of 145 values in the second certification.
- **One page per file.** Multi-page invoices are not supported.

## Data and licence

All invoices are synthetic. No real Aadhaar, PAN, bank or medical records are used. To generate a small sample set:

```bash
PYTHONPATH=src .venv/bin/python -m satyapan.datagen.build --split sample
```

Handwriting uses macOS fonts, so those images differ on other systems.

The receipt benchmark uses [CORD v2](https://huggingface.co/datasets/naver-clova-ix/cord-v2) by NAVER CLOVA (Park et al.,
2019), [CC-BY-4.0](https://creativecommons.org/licenses/by/4.0/). Its images are not in this repository. Rebuild them (about
240 MB) with:

```bash
uv run --no-project --with pyarrow python scripts/build_cord.py test
```

The code is licensed under [Apache-2.0](LICENSE). Third-party fonts, code and labels are listed in [NOTICE](NOTICE). The
diagrams are drawn by [docs/images/build.py](docs/images/build.py).
