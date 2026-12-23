"""Narration with Kokoro-82M (hexgrad/Kokoro-82M, Apache-2.0), voice af_heart. One WAV per line, so any line can be redone.
usage: tts-env/bin/python demo/film/tts.py [scene ids]  ->  demo/audio/lines/*.wav + demo/film/words.json"""
import json, re, sys, warnings
from pathlib import Path
import numpy as np, soundfile as sf
warnings.filterwarnings("ignore")
from kokoro import KPipeline
here = Path(__file__).parent; out = here.parent / "audio" / "lines"; out.mkdir(parents=True, exist_ok=True)
cfg = json.loads((here / "script.json").read_text())
wp = here / "words.json"; words = json.loads(wp.read_text()) if wp.exists() else {}
p = KPipeline(lang_code="a", repo_id="hexgrad/Kokoro-82M")
SR = 24000
for sc in cfg["scenes"]:
    if sys.argv[1:] and sc["id"] not in sys.argv[1:]: continue
    for i, line in enumerate(sc["lines"]):
        said = line
        for k in sorted(cfg["say"], key=len, reverse=True):
            said = re.sub(rf"(?<![\w\[]){re.escape(k)}(?!\w)", lambda _: cfg["say"][k], said)
        audio, toks, off = [], [], 0.0
        for r in p(said, voice=cfg["voice"], speed=cfg["speed"]):
            a = r.audio.numpy()
            for t in r.tokens:
                if t.start_ts is not None: toks.append([t.text, round(off + t.start_ts, 3), round(off + (t.end_ts or t.start_ts), 3)])
            audio.append(a); off += len(a) / SR
        a = np.concatenate(audio)
        # trim Kokoro's own silence, keep 40 ms either side
        loud = np.flatnonzero(np.abs(a) > .006); lo, hi = max(0, loud[0] - 960), min(len(a), loud[-1] + 960)
        a = a[lo:hi]; toks = [[w, max(0, round(s - lo / SR, 3)), round(e - lo / SR, 3)] for w, s, e in toks]
        key = f"{sc['id']}_{i+1}"; sf.write(out / f"{key}.wav", a, SR, subtype="PCM_24")
        words[key] = {"dur": round(len(a) / SR, 3), "words": toks}
        print(key, words[key]["dur"], flush=True)
wp.write_text(json.dumps(words, ensure_ascii=False, indent=0))
print("speech", round(sum(v["dur"] for v in words.values()), 1))
