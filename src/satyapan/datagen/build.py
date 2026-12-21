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


def build(split: str, n: int, seed: int, templates: list[str], scenario_mix: dict, degrade_p: float,
          out_dir: Path) -> Path:
    rng = random.Random(seed)
    img_dir = out_dir / split / "images"
    img_dir.mkdir(parents=True, exist_ok=True)
    manifest = ROOT / "data" / "manifests" / f"{split}.jsonl"
    manifest.parent.mkdir(parents=True, exist_ok=True)
    names, weights = zip(*scenario_mix.items())
    with sync_playwright() as pw, open(manifest, "w") as mf:
        browser = pw.chromium.launch()
        page = browser.new_page(device_scale_factor=1.6)
        for k in range(n):
            doc_id = f"{split}-{k:04d}"
            tpl = templates[k % len(templates)]
            scenario = rng.choices(names, weights)[0]
            inv = make_invoice(rng, doc_id, tpl, scenario)
            page.set_viewport_size({"width": 860, "height": 600})
            page.set_content(render_html(inv), wait_until="load")
            png = page.locator("body").screenshot()
            img = cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_COLOR)
            if rng.random() < degrade_p:
                kind = rng.choice(DEGRADATIONS[1:])
                sev = round(rng.uniform(0.2, 1.0), 2)
            else:
                kind, sev = "none", 0.0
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


SPLITS = {  # name: (n, seed, templates, scenario_mix, degrade_p)
    "dev": (150, 101, ["T1", "T2", "T3", "T4"], SCENARIOS, 0.5),
    "calib": (250, 202, ["T1", "T2", "T3", "T4"], SCENARIOS, 0.5),
    "test_seen": (200, 303, ["T1", "T2", "T3", "T4"], SCENARIOS, 0.5),
    "test_heldout": (200, 404, ["T5", "T6"], SCENARIOS, 0.5),
    "stress": (120, 505, ["T1", "T2", "T3", "T4", "T5", "T6"], STRESS_SCENARIOS, 0.85),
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
