# Satyapan: zero silent errors on GST invoices

Satyapan (सत्यापन, "verification") reads GST invoices with [Patram 1.5](https://huggingface.co/bharatgenai/Patram1.5-7B).
It reads every field more than once, checks the values against each other, and shows a person the ones it can't back up.

Built for the Patram Innovision Hackathon by BharatGen, Track 3, "Zero silent errors".

![A synthetic GST invoice from the pilot. Two of Patram's three reads turned the letter O in the buyer's GSTIN into a zero.](app/static/site/invoice.webp)

On this invoice, two of Patram's three reads turned the letter O in the buyer's GSTIN into a zero, so a majority vote picks
the wrong one. The GSTIN's check digit fails for the zero and passes for the O. Satyapan suggests the O and asks a person.
The figures also say ₹76,700 while the words say twenty six thousand seven hundred. Only a person can settle that.

## Status

**Calibration is done and the rules are frozen. Certification is running. There is no coverage, risk or certification result yet,** and until there is, the system accepts
nothing automatically. What exists today is a pilot on 20 synthetic development invoices (160 fields):

| System | Fields let through | Unsafe | Invoices affected |
|---|---:|---:|---:|
| Raw Patram | 157 | 22 | 11 |
| Patram, respecting its own "I don't know" | 152 | 18 | 11 |
| Two reads agree | 135 | 8 | 7 |
| Satyapan's checks, before the risk model | 124 | 0 | 0 |

This shows how the system behaves. It is not an accuracy claim: the sample is small, and two rules were improved after
seeing these invoices. Known failures are in the [write-up](docs/WRITEUP.md), and per-module status is in the
[audit](docs/AUDIT.md).

## Try it

**Online:** https://priyansh2308-satyapan.static.hf.space, with the stored Patram answers for the 20 pilot and 300 calibration
invoices. Your edits stay in your browser. It can't read a new invoice; [the command below](#check-your-own-invoice) can.

**On your computer:**

Needs Python 3.12 and [uv](https://docs.astral.sh/uv/). No GPU and no model download.

```bash
uv venv .venv --python 3.12
uv pip install --python .venv/bin/python -r requirements.txt
PYTHONPATH=src:. .venv/bin/python -m uvicorn app.server:app --port 8321
```

Open http://localhost:8321 for the introduction and http://localhost:8321/review for the review desk. The desk shows the
stored Patram reads of the 20 pilot invoices. It does not call the model, so it can't read a new upload. The next section can.

## Check your own invoice

```bash
PYTHONPATH=src .venv/bin/python -m satyapan.check data/generated/dev/images/dev-0000.png
```

This prints each field with its decision, the reason, and Patram's answers where they differ. `--json result.json` saves
everything. For the pilot invoices it uses the stored answers. A new PNG, JPG or PDF needs Patram itself:

| Where Patram runs | How |
|---|---|
| Kaggle's free GPUs | Open [notebooks/check_your_invoice.ipynb](notebooks/check_your_invoice.ipynb) in Kaggle and follow its three steps |
| Your NVIDIA GPU (one with about 22 GB, or two with 15 GB) | Add `--gpu --download`, with `HF_TOKEN` set for an account that has access to the weights. Install the package versions from the notebook first |
| A Patram 1.5 server with the OpenAI chat format | Set `PATRAM_URL`, and `PATRAM_API_KEY` if it needs one |

If Patram can't be reached, the command says so and gives no result. An invoice took about two minutes on average on 2x T4.
Answers about your files are kept in `~/.cache/satyapan/answers`, outside the repository. The command reads one page per
file, scales large photos down to 1,800 pixels, and has been tested on synthetic English invoices only.

The live GPU path of this command has not been run yet. It uses the same model code, versions and prompts as our Kaggle
evaluation runs, which have.

## Reproduce the numbers

Every raw Patram answer is stored in `results/`, so nothing here needs a GPU.

```bash
.venv/bin/python -m playwright install chromium                          # the layout tests need a browser
PYTHONPATH=src:. .venv/bin/python -m pytest -q tests                     # all tests
PYTHONPATH=src .venv/bin/python scripts/build_site_data.py               # recompute the pilot table from stored reads
PYTHONPATH=src .venv/bin/python -m satyapan.playground.analyse           # rescore the Playground sample
```

`bash scripts/run_evaluation.sh` runs the full evaluation from stored evidence. It stops with a message until the
calibration evidence is added.

To read invoices with the model you need a GPU setup with room for about 16 GB of weights, and access to them on Hugging
Face. We use Kaggle's free 2x T4: see [scripts/kaggle_run.py](scripts/kaggle_run.py) and
[serving/patram_server.py](serving/patram_server.py).

## How it works

1. Patram reads the whole invoice, then each field on its own. Fields still in doubt get a third, enlarged read.
2. Ordinary code checks what an invoice says twice: GSTIN check digit, line items, tax plus taxable value, words against figures.
3. Any failed check, disagreement or "I don't know" sends the field to a person.
4. Only fields the page states twice, the GSTINs and amounts, can be accepted. Invoice number, date and place of supply always go to a person.

These rules were chosen on 300 calibration invoices and are tested once on 400 others, counting invoices with any wrongly
accepted field. They replaced a risk model that could accept nothing on calibration. The [protocol](docs/EVALUATION_PROTOCOL.md)
dates every change.

| Read more | |
|---|---|
| [Write-up](docs/WRITEUP.md) ([PDF](docs/WRITEUP.pdf)) | Problem, approach, results so far, failures |
| [Evaluation protocol](docs/EVALUATION_PROTOCOL.md) | Splits, statistics and success criteria |
| [Experiment log](docs/EXPERIMENTS.md) | Every run, bug and protocol change |
| [Architecture](docs/ARCHITECTURE.md) | Modules, hard gates and security |
| [Research](docs/RESEARCH.md), [decision](docs/DECISION.md) | Notes from the first day, kept as written apart from marked updates |

## Data

All invoices are synthetic. No real Aadhaar, PAN, bank or medical records are used. The repository holds every split's
answers and image hashes, and the images of the 20 pilot invoices. To generate a small sample set:

```bash
PYTHONPATH=src .venv/bin/python -m satyapan.datagen.build --split sample
```

Handwriting uses macOS fonts, so those images differ on other systems.

A benchmark on real receipts is built but not yet run. It uses [CORD v2](https://huggingface.co/datasets/naver-clova-ix/cord-v2)
by NAVER CLOVA (Park et al., 2019), [CC-BY-4.0](https://creativecommons.org/licenses/by/4.0/). Its images are not in this
repository. Rebuild them (about 240 MB) with:

```bash
uv run --no-project --with pyarrow python scripts/build_cord.py test
```

## Licence

[Apache-2.0](LICENSE). Third-party fonts, code and labels are listed in [NOTICE](NOTICE).
