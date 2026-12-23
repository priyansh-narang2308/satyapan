"""Build a synthetic split: render → degrade → hash → manifest.

usage: python -m satyapan.datagen.build --split dev --n 150 --seed 101 --templates T1,T2,T3,T4
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
from pathlib import Path

import cv2
import numpy as np
from playwright.sync_api import sync_playwright

from satyapan.datagen.degrade import DEGRADATIONS, apply
from satyapan.datagen.invoice import SCENARIOS, make_invoice, manifest_record
from satyapan.datagen.templates import render_html

ROOT = Path(__file__).resolve().parents[3]
STRESS_SCENARIOS = {k: v for k, v in SCENARIOS.items() if k != "clean"}


def stratified(rng: random.Random, n: int, weights: dict) -> list[str]:
    """Largest-remainder quotas (every category with weight > 0 gets at least 1 when n allows), shuffled."""
    tot = sum(weights.values())
    raw = {k: n * w / tot for k, w in weights.items()}
    q = {k: int(v) for k, v in raw.items()}
    for k in sorted(raw, key=lambda k: raw[k] - q[k], reverse=True)[: n - sum(q.values())]:
        q[k] += 1
    if n >= len(weights):
        for k in q:
            if q[k] == 0:
                donor = max(q, key=q.get)
                q[donor] -= 1
                q[k] = 1
    out = [k for k, c in q.items() for _ in range(c)]
    rng.shuffle(out)
    return out


def build(split: str, n: int, seed: int, templates: list[str], scenario_mix: dict, degrade_p: float,
          out_dir: Path) -> Path:
    rng = random.Random(seed)
    img_dir = out_dir / split / "images"
    img_dir.mkdir(parents=True, exist_ok=True)
    manifest = ROOT / "data" / "manifests" / f"{split}.jsonl"
    manifest.parent.mkdir(parents=True, exist_ok=True)
    scenarios = stratified(rng, n, scenario_mix)
    n_deg = round(n * degrade_p)
    kinds = stratified(rng, n_deg, {k: 1 for k in DEGRADATIONS[1:]}) + ["none"] * (n - n_deg)
    rng.shuffle(kinds)
    with sync_playwright() as pw, open(manifest, "w") as mf:
        browser = pw.chromium.launch()
        page = browser.new_page(device_scale_factor=1.6)
        for k in range(n):
            doc_id = f"{split}-{k:04d}"
            tpl = templates[k % len(templates)]
            scenario = scenarios[k]
            inv = make_invoice(rng, doc_id, tpl, scenario)
            page.set_viewport_size({"width": 860, "height": 600})
            page.set_content(render_html(inv), wait_until="load")
            png = page.locator("body").screenshot()
            img = cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_COLOR)
            kind = kinds[k]
            sev = round(rng.uniform(0.2, 1.0), 2) if kind != "none" else 0.0
            img = apply(img, kind, sev, rng)
            path = img_dir / f"{doc_id}.png"
            cv2.imwrite(str(path), img, [cv2.IMWRITE_PNG_COMPRESSION, 6])
            rec = manifest_record(inv)
            rec.update(split=split, source="synthetic", image=str(path.relative_to(ROOT)),
                       sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                       degradation={"kind": kind, "severity": sev}, seed=seed, index=k)
            mf.write(json.dumps(rec, default=str) + "\n")
        browser.close()
    return manifest


SPLITS = {  # name: (n, seed, templates, scenario_mix, degrade_p).  See docs/EVALUATION_PROTOCOL.md.
    "dev": (150, 101, ["T1", "T2", "T3", "T4"], SCENARIOS, 0.5),        # engineering, prompt work, Playground
    "calib": (300, 202, ["T1", "T2", "T3", "T4"], SCENARIOS, 0.5),      # fit risk model + choose threshold
    "certify": (400, 303, ["T1", "T2", "T3", "T4"], SCENARIOS, 0.5),    # frozen threshold, certification only
    "certify2": (400, 606, ["T1", "T2", "T3", "T4"], SCENARIOS, 0.5),   # second attempt, after `certify` was used and failed
    "test_heldout": (250, 404, ["T5", "T6"], SCENARIOS, 0.5),           # unseen layouts
    "stress": (140, 505, ["T1", "T2", "T3", "T4", "T5", "T6"], STRESS_SCENARIOS, 0.85),  # adversarial
}

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", required=True, choices=list(SPLITS) + ["sample"])
    ap.add_argument("--n", type=int)
    ap.add_argument("--out", default=str(ROOT / "data" / "generated"))
    a = ap.parse_args()
    if a.split == "sample":
        n, seed, tpls, mix, dp = 12, 7, ["T1", "T2", "T3", "T4", "T5", "T6"], SCENARIOS, 0.3
    else:
        n, seed, tpls, mix, dp = SPLITS[a.split]
    print(build(a.split, a.n or n, seed, tpls, mix, dp, Path(a.out)))
