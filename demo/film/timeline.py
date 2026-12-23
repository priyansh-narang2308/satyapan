"""Places every narration line on the film's clock. Writes film/timeline.json, audio/voiceover.wav, subtitles.srt/.ass."""
import json, re
from pathlib import Path
import numpy as np, soundfile as sf
here = Path(__file__).parent; demo = here.parent
cfg = json.loads((here / "script.json").read_text()); W = json.loads((here / "words.json").read_text())
SR, GAP, FPS = 24000, .42, 30
t, scenes, lines = 0.0, [], []
for sc in cfg["scenes"]:
    s0 = t; t += sc["lead"]
    for i, text in enumerate(sc["lines"]):
        k = f"{sc['id']}_{i+1}"
        t += GAP if i else 0
        lines.append({"id": k, "text": text, "start": round(t, 3), "end": round(t + W[k]["dur"], 3),
                      "words": [[w, round(t + a, 3), round(t + b, 3)] for w, a, b in W[k]["words"]]})
        t += W[k]["dur"]
    t = round((t + sc["tail"]) * FPS) / FPS
    scenes.append({"id": sc["id"], "start": round(s0, 4), "end": round(t, 4)})
total = t
assert total < 179, total
a = np.zeros(int(total * SR) + 1, np.float32)
for l in lines:
    x, _ = sf.read(demo / "audio" / "lines" / f"{l['id']}.wav", dtype="float32"); o = int(l["start"] * SR); a[o:o + len(x)] += x
sf.write(demo / "audio" / "voiceover_raw.wav", a, SR, subtype="PCM_24")

# Subtitles: up to 2 lines of 42 characters, split at punctuation, timed from Kokoro's own word times.
def cues(l):
    toks = l["text"].split(); spoken = [w for w in l["words"] if re.search(r"\w", w[0])]
    # give every written word a time by its share of the spoken words' characters
    norm = lambda s: re.sub(r"\W", "", s).lower()
    j, times = 0, []
    for n, w in enumerate(toks):
        need, got, st, en = norm(w), "", None, None
        while j < len(spoken) and len(got) < len(need):
            got += norm(spoken[j][0]); st = spoken[j][1] if st is None else st; en = spoken[j][2]; j += 1
        times.append((w, st if st is not None else times[-1][2], en if en is not None else times[-1][2]))
    out, cur = [], []
    WEAK = {"a", "an", "the", "of", "on", "in", "and", "or", "so", "goes", "every", "six", "two", "new", "for", "this"}
    def wrap(ws):
        s = " ".join(w[0] for w in ws)
        if len(s) <= 42: return [s]
        best = None
        for i in range(1, len(ws)):
            x, y = " ".join(w[0] for w in ws[:i]), " ".join(w[0] for w in ws[i:])
            c = abs(len(x) - len(y)) - 14 * (x[-1] in ",.") + 12 * (x.split()[-1].lower() in WEAK)  # break after punctuation, not after a small word
            if max(len(x), len(y)) <= 42 and (best is None or c < best[0]): best = (c, [x, y])
        return best and best[1]
    i = 0
    while i < len(times):
        n = len(times)
        while wrap(times[i:n]) is None: n -= 1
        if n < len(times):  # break at the last punctuation that leaves a fair chunk
            for m in range(n, i + 2, -1):
                if re.search(r"[.,:;?]$", times[m - 1][0]): n = m; break
        if 0 < len(times) - n < 3: n = max(i + 2, len(times) - 4) if not re.search(r"[.,]$", times[n - 1][0]) else n
        out.append({"lines": wrap(times[i:n]), "start": times[i][1], "end": times[n - 1][2]}); i = n
    return out
subs = [c for l in lines for c in cues(l)]
for c, n in zip(subs, subs[1:] + [None]):
    c["end"] = round(min(c["end"] + .35, (n["start"] - .04) if n else total), 3)
def ts(x, sep=","): h, r = divmod(x, 3600); m, s = divmod(r, 60); return f"{int(h):02}:{int(m):02}:{int(s):02}{sep}{int(round(s % 1 * 1000)) % 1000:03}"
def at(x): cs = int(round(x * 100)); return f"{cs // 360000}:{cs // 6000 % 60:02}:{cs // 100 % 60:02}.{cs % 100:02}"
(demo / "subtitles.srt").write_text("".join(f"{i}\n{ts(c['start'])} --> {ts(c['end'])}\n" + "\n".join(c["lines"]) + "\n\n" for i, c in enumerate(subs, 1)))
(demo / "subtitles.ass").write_text("""[Script Info]
Title: Satyapan demo film
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Film,Inter,38,&H00E6F0F4,&H00E6F0F4,&H000C0D0B,&H00000000,0,0,0,0,100,100,0,0,1,2,0,2,200,200,40,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
""" + "".join(f"Dialogue: 0,{at(c['start'])},{at(c['end'])},Film,,0,0,0,,{chr(92).join([c['lines'][0]] + ['N' + x for x in c['lines'][1:]])}\n" for c in subs))
(here / "timeline.json").write_text(json.dumps({"fps": FPS, "total": total, "scenes": scenes, "lines": lines, "subs": subs}, ensure_ascii=False, indent=1))
print("total", total); [print(s) for s in scenes]; [print(c["start"], c["end"], c["lines"]) for c in subs]
