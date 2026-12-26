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

## When the second certification is scored

Slides 7 and 8 show the first attempt, which did not pass, and say that the second is being read, as of 24 December 2026. Update those two slides, notes 3, 7 and 8, and the "Not done yet" list on slide 9. Keep the first attempt visible, and say which set each number comes from.

## Audit against the judging rubric

| Criterion | Points | Where the deck answers it | What is still missing |
|---|---|---|---|
| Evaluation quality | 25 | Slide 7: separate sets, pass mark fixed beforehand, fair baselines, public receipts. Slide 8: what the result is not | A passed certification, and held-out, stress and receipt results |
| Results | 25 | Slide 8: four systems on the same answers, the confidence comparison, the cost in extra review | The 1% target. The independent result shown (first certification) missed it |
| Use of Patram 1.5 | 20 | Slides 4 and 5: five uses with real prompts and answers, and the abilities not used | Nothing planned |
| Problem and impact | 15 | Slides 2 and 9 | Evidence from real users or real invoices |
| Demo and documentation | 15 | Slides 3 and 9, film link on slide 10 | Upload in the app. The review desk is now online (link in the main README) |

The deck does not prove these results. The code, data, prompts and evaluation scripts in this repository are what can be checked.

Icons: [Lucide](https://lucide.dev) (ISC licence).
