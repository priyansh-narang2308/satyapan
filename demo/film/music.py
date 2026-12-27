"""Original instrumental for the film, synthesised here from sine waves and filtered noise: no samples, no third-party material.
Writes demo/audio/background_music.wav, demo/audio/voiceover.wav and demo/audio/final_mix.wav, and prints the loudness checks."""
import json, re, subprocess
from pathlib import Path
import numpy as np, soundfile as sf
from scipy.signal import butter, fftconvolve, resample_poly, sosfilt, sosfiltfilt
here = Path(__file__).resolve().parent; aud = here.parent / "audio"; SR = 48000; rng = np.random.default_rng(7)
T = json.loads((here / "timeline.json").read_text()); S = {s["id"]: s for s in T["scenes"]}; N = round(T["total"] * SR); tt = np.arange(N) / SR
hz = lambda m: 440 * 2 ** ((m - 69) / 12)
def env(points): return np.interp(tt, *zip(*points))
def add(buf, at, x, g=1, pan=0):
    i = max(0, int(at * SR)); n = min(len(x), N - i)
    if n > 0: buf[i:i + n, 0] += x[:n] * g * np.cos((pan + 1) * np.pi / 4); buf[i:i + n, 1] += x[:n] * g * np.sin((pan + 1) * np.pi / 4)
def pad(m, d):                       # three slightly detuned voices with soft upper partials
    n = int(d * SR); t = np.arange(n) / SR; x = 0
    for c in (-5, 0, 6):
        f = hz(m) * 2 ** (c / 1200); x = x + sum(np.sin(2 * np.pi * f * k * t + rng.uniform(0, 6.28)) / k ** 2.1 for k in (1, 2, 3, 4))
    a = np.minimum(1, t / 2.6) * np.minimum(1, (d - t) / 3.2); return x * np.sin(np.clip(a, 0, 1) * np.pi / 2) ** 2 / 3
def key(m, v=1.):                    # felt piano: decaying partials, the high ones fading first
    t = np.arange(int(4.5 * SR)) / SR; f = hz(m)
    x = sum(np.sin(2 * np.pi * f * k * np.sqrt(1 + .0004 * k * k) * t) * np.exp(-t * (.9 + .55 * k) * (f / 262) ** .35) / k ** 1.7 for k in range(1, 7))
    return x * np.minimum(1, t / .006) * v
bar = 5.2; prog = [[38, 57, 62, 65, 69], [34, 58, 62, 65, 69], [41, 57, 60, 65, 72], [36, 55, 60, 64, 67], [38, 57, 62, 65, 69], [31, 58, 62, 67, 70], [34, 58, 62, 65, 70], [36, 57, 60, 65, 67]]
end = [41, 57, 60, 65, 72]; P, K, U = (np.zeros((N, 2)) for _ in range(3)); bars = int(np.ceil(T["total"] / bar))
for b in range(bars):
    at = b * bar; c = end if at > S["s10"]["start"] - 1 else prog[b % 8]
    for i, m in enumerate(c): add(P, at, pad(m, bar + 3), .5 if i == 0 else .22, [0, -.5, .4, -.2, .6][i])
    live = at > S["s2"]["start"] - 1
    for j, (m, off) in enumerate(((c[3], 0), (c[4], 1.3), (c[2] + 12, 2.6), (c[3], 3.9))):
        if live or j == 0: add(K, at + off + rng.normal(0, .012), key(m + 0, .75 if j else 1), .34, [-.25, .2, .35, -.1][j])
    for j in range(16):              # gentle electronic texture
        m = c[1 + (j * 3) % 4] + 12; t = np.arange(int(.5 * SR)) / SR; add(U, at + j * bar / 16, np.sin(2 * np.pi * hz(m) * t) * np.exp(-t * 11) * np.minimum(1, t / .008), .11, .7 * np.sin(j * 1.9))
a = lambda k, d=0: S[k]["start"] + d
P *= env([(0, 0), (2.5, .8), (a("s2"), 1), (a("s6"), 1), (a("s6", 4), .75), (a("s7"), .9), (a("s8", 4), 1.15), (a("s10"), 1.1), (T["total"] - 4.5, 1), (T["total"] - .4, 0), (T["total"], 0)])[:, None]
K *= env([(0, .55), (a("s2"), .9), (a("s6"), .9), (a("s6", 3), .5), (a("s7"), .85), (a("s8"), 1.1), (T["total"] - 4.5, .9), (T["total"] - .4, 0), (T["total"], 0)])[:, None]
U *= env([(0, 0), (a("s3"), 0), (a("s3", 6), .7), (a("s4"), .9), (a("s6", -1), .8), (a("s6", 2), 0), (a("s7"), 0), (a("s8"), .6), (a("s8", 8), 1.2), (a("s10", -1), .9), (a("s10", 3), 0), (T["total"], 0)])[:, None]
n = int(3.2 * SR); ir = rng.normal(size=(n, 2)) * np.exp(-np.arange(n) / SR * 1.9)[:, None]; ir = sosfilt(butter(2, [180, 4200], "band", fs=SR, output="sos"), ir, axis=0); ir /= np.sqrt((ir ** 2).sum(0))
dry = P + K + U; wet = np.stack([fftconvolve(dry[:, c], ir[:, c])[:N] for c in (0, 1)], 1); mus = sosfilt(butter(2, 7000, "low", fs=SR, output="sos"), dry * .75 + wet * .5, axis=0); mus = sosfilt(butter(2, 32, "high", fs=SR, output="sos"), mus, axis=0)
def loud(p):
    e = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(p), "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr.split("Summary:")[1]
    return float(re.search(r"I:\s+(-?[\d.]+)", e)[1]), float(re.search(r"Peak:\s+(-?[\d.]+)", e)[1])
def level(x, target, p):             # scale to a loudness, hold peaks under -1.6 dBTP with a smooth 4x-oversampled limiter
    sf.write(p, x / max(1, np.abs(x).max()), SR, subtype="FLOAT"); x = x / max(1, np.abs(x).max()) * 10 ** ((target - loud(p)[0]) / 20); lim = 10 ** (-1.6 / 20)
    pk = np.abs(resample_poly(x, 4, 1, axis=0)).max(1).reshape(-1, 4).max(1); g = np.minimum(1, lim / np.maximum(pk, 1e-9))
    w = int(.004 * SR); from_min = np.lib.stride_tricks.sliding_window_view(np.pad(g, w, constant_values=1), 2 * w + 1).min(1); k = np.hanning(2 * w + 1); g = np.convolve(np.pad(from_min, w, constant_values=1), k / k.sum(), "valid")
    x = x * g[:, None]; sf.write(p, x, SR, subtype="PCM_24"); return x
v, vr = sf.read(aud / "voiceover_raw.wav"); v = resample_poly(v, SR, vr)[:N]; v = np.pad(v, (0, N - len(v))); v = sosfilt(butter(2, 75, "high", fs=SR, output="sos"), v)
voice = level(np.stack([v, v], 1), -16.3, aud / "voiceover.wav"); music = level(mus, -27.5, aud / "background_music.wav")
e = np.sqrt(np.maximum(sosfiltfilt(butter(1, 3, "low", fs=SR, output="sos"), voice[:, 0] ** 2), 0)); duck = 1 - .42 * np.clip(e / .04, 0, 1)   # about 5 dB lower under the voice
mix = level(voice + music * duck[:, None], -16.0, aud / "final_mix.wav")
for f in ("voiceover", "background_music", "final_mix"): print(f, "LUFS %.1f, true peak %.1f dB" % loud(aud / f"{f}.wav"), round(sf.info(aud / f"{f}.wav").duration, 2), "s")
sf.write(aud / "_ducked.wav", music * duck[:, None], SR, subtype="PCM_24"); print("music as heard", loud(aud / "_ducked.wav")); (aud / "_ducked.wav").unlink()
