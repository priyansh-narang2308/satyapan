# Production notes

`final/SATYAPAN_DEMO.mp4` is made entirely on one Mac from this repository. No paid service and no generated imagery.

## What is real

- **The application footage** is the real app from `app/`, driven with real mouse input and photographed frame by frame at twice its size. The only thing added to the page is a drawn pointer. Outlines, connecting lines and camera moves are added over the footage.
- **The readings** are Patram 1.5's stored answers for the calibration invoices, made earlier on Kaggle GPUs. The app shows stored readings. Nothing in the film is a live model call, and the film does not claim one.
- **The invoices** are synthetic. The opening shows calib-0027 as its template renders it, then the blurred image that Patram was given.
- **The numbers** are read by `film/results.py`. It reads the stored reports of both certifications, the stress test, the unseen layouts, the receipts and the small eight-invoice study, and stops if one no longer matches the narration. The invoices shown in the app are calibration invoices.
- **Reviews made while filming** go to a temporary folder, never to `results/`.

## What the film leaves out

- **Upload and live processing:** the app has neither, so there is no upload clip.
- **An evaluation page:** the app has none. The results scene is a motion graphic of the measured numbers, and `recording/evaluation.mp4` is that scene.
- **Full coverage:** 1,250 of 2,000 values are the five fields Satyapan may accept. The screen also says that 39% were accepted counting all eight fields.
- **Real invoices:** none were tested, and the film does not say otherwise. The 100 real documents are shop receipts.

## Rebuild

Needs ffmpeg, Node, and the project's `.venv`. `$W` is any working folder outside the repository.

```bash
uv venv --python 3.12 $W/tts && uv pip install --python $W/tts/bin/python kokoro==0.9.4 torch==2.8.0 soundfile scipy
(mkdir -p $W/rend && cd $W/rend && npm i playwright-core@1.66.1)

PYTHONPATH=src .venv/bin/python demo/film/results.py  # numbers
.venv/bin/python demo/film/assets.py             # clean invoice, walls of thumbnails
$W/tts/bin/python demo/film/tts.py               # narration
$W/tts/bin/python demo/film/timeline.py          # timing, subtitles
$W/tts/bin/python demo/film/music.py             # music, mix, loudness report
.venv/bin/python demo/film/app_copy.py           # leave running: the app, for filming
node demo/film/record.mjs $W/rend $W/clips       # films the app
node demo/film/render.mjs $W/rend $W/clips $W/frames 5
demo/film/assemble.sh $W/frames $W/clips
```

The words are in `film/script.json`. If the narration changes, run everything from `tts.py` down, because the camera, pointer and highlights take their timing from the spoken words.

## Licences

| Part | Source | Licence |
|---|---|---|
| Voice | Kokoro-82M, `af_heart` | Apache-2.0 |
| Typeface | Inter | SIL OFL 1.1, `film/Inter-LICENSE.txt` |
| Wordmark typeface | Anek, from the app | SIL OFL 1.1 |
| Music | Written for this film | `audio/MUSIC_LICENCE.md` |

The subtitles are burned in. `subtitles.srt` and `subtitles.ass` carry the same text and times. Turn a player's own subtitles off to avoid seeing them twice.
