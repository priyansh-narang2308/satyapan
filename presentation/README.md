# Pitch deck

| File | What it is |
|---|---|
| `SATYAPAN_PITCH_DECK.pptx` | The deck: ten 16:9 slides. Text, tables, diagrams and all three charts are native and editable |
| `SATYAPAN_PITCH_DECK.pdf` | The same slides with fonts embedded. Use this if Inter is not installed |
| `SPEAKER_NOTES.md` | Purpose, message, script, transition, detail and likely questions for each slide (also in the notes pane) |
| `DESIGN_SYSTEM.md` | Colours, type, grid and rules |
| `generate_deck.js`, `notes.js` | Build the deck and the notes |
| `metrics.py`, `metrics.json` | Compute the results on slides 2, 6, 7 and 8 from the stored evidence |
| `submission/`, `snapshots.py` | The 15 submission snapshots, and the script that photographs the running app for them |
| `capture.mjs`, `graphics.py`, `export_pdf.sh` | App photographs, invoice crops and icons, PDF export |

**Fonts.** Install the two files in `assets/fonts` before editing the PowerPoint file. Without them PowerPoint substitutes another font; the layout has room for that, but the PDF is the reference.

## Rebuild

```bash
PYTHONPATH=src:. .venv/bin/python presentation/metrics.py
npm install --prefix ~/.cache/satyapan-deck pptxgenjs jszip lucide-static
NODE_PATH=~/.cache/satyapan-deck/node_modules node presentation/generate_deck.js
presentation/export_pdf.sh   # macOS with Keynote
```

New photographs also need the app running (`uvicorn app.server:app --port 8321`) and `playwright-core`.

## When the held-out layouts are scored

Slide 7 lists them as being read, as of 27 December 2026. Update that table, note 7, and the "Not done yet" list on slide 9. The receipts are scored: 9 unsafe values among 163 accepted. Slide 8 shows the second certification and the stress test, and mentions the first attempt. Keep that attempt visible.

## Audit against the judging rubric

| Criterion | Points | Where the deck answers it | What is still missing |
|---|---|---|---|
| Evaluation quality | 25 | Slide 7: separate sets, pass mark fixed beforehand, fair baselines, public receipts. Slide 8: what the result is not | Held-out result |
| Results | 25 | Slide 8: four systems on the same answers, the confidence comparison, the cost in extra review, the passed certification and the stress test. Slide 9: the failure on real receipts | Real invoices |
| Use of Patram 1.5 | 20 | Slides 4 and 5: five uses with real prompts and answers, and the abilities not used, with counts from 8 invoices | Nothing planned |
| Problem and impact | 15 | Slides 2 and 9 | Evidence from real users or real invoices |
| Demo and documentation | 15 | Slides 3 and 9, film link on slide 10 | Upload in the app. The review desk is now online (link in the main README) |

The deck does not prove these results. The code, data, prompts and evaluation scripts in this repository are what can be checked.

Icons: [Lucide](https://lucide.dev) (ISC licence).
