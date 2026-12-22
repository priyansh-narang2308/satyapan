"""Build a CORD v2 receipt split (CC-BY-4.0, Park et al. 2019) from the pinned public file: images and manifest.

usage: uv run --no-project --with pyarrow python scripts/build_cord.py {test,validation} [--file x.parquet]
Downloads about 240 MB unless --file is given. Rules: docs/EVALUATION_PROTOCOL.md, "CORD receipts".
"""
import argparse
import hashlib
import json
import sys
import tempfile
import urllib.request
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from satyapan.validate.receipts import parse_receipt_amount  # noqa: E402

REV = "7f0115a4b758a71d6473b8d085751692da2fef98"
FILES = {"test": ("test-00000-of-00001-9c204eb3f4e11791.parquet",
                  "51c65f1788faff392abe2a0b55b023eb23e9be551c509138eaa3a832514224e7"),
         "validation": ("validation-00000-of-00001-cc3c5779fe22e8ca.parquet",
                       "0d0f6dac11fdcc549de2746aa9f53136a3bc22a2a1aff2b0b847f7622ad60c15")}
LABELS = {"receipt_total": ("total", "total_price"), "receipt_subtotal": ("sub_total", "subtotal_price"),
          "receipt_tax": ("sub_total", "tax_price")}


def record(doc_id: str, gt: dict, image: str, sha: str) -> dict:
    """Fields with a clear label expect ACCEPT; unlabelled ones expect ABSTAIN; unusable labels are left out."""
    truth, expected, left_out = {}, {}, []
    for f, (section, key) in LABELS.items():
        s = gt["gt_parse"].get(section) or {}
        raw = s.get(key) if isinstance(s, dict) else s
        value = parse_receipt_amount(raw) if isinstance(raw, str) else None
        if raw is not None and value is None:
            left_out.append(f)
            continue
        truth[f], expected[f] = None if raw is None else raw, "ABSTAIN" if raw is None else "ACCEPT"
    return {"doc_id": doc_id, "source": "CORD v2 (CC-BY-4.0)", "domain": "receipt", "image": image, "sha256": sha,
            "cord_image_id": gt["meta"]["image_id"], "fields": list(truth), "fields_left_out": left_out,
            "truth": truth, "expected": expected, "occluded_fields": [], "scenario": "receipt",
            "degradation": {"kind": "as_photographed"}, "template": "cord", "injection_text": None}


def main() -> None:
    import pyarrow.parquet as pq
    ap = argparse.ArgumentParser()
    ap.add_argument("part", choices=FILES)
    ap.add_argument("--file", type=Path)
    a = ap.parse_args()
    name, want = FILES[a.part]
    with tempfile.TemporaryDirectory() as t:
        path = a.file or Path(t) / name
        if not a.file:
            urllib.request.urlretrieve(
                f"https://huggingface.co/datasets/naver-clova-ix/cord-v2/resolve/{REV}/data/{name}", path)
        got = hashlib.sha256(path.read_bytes()).hexdigest()
        if got != want:
            raise SystemExit(f"{name}: sha256 {got} is not the pinned file")
        rows = pq.read_table(path).to_pylist()
    split = {"test": "cord_test", "validation": "cord_val"}[a.part]
    out = ROOT / "data/generated" / split / "images"
    out.mkdir(parents=True, exist_ok=True)
    recs = []
    for i, r in enumerate(rows):
        doc_id, img = f"{split}-{i:04d}", r["image"]["bytes"]
        (out / f"{doc_id}.png").write_bytes(img)
        recs.append(record(doc_id, json.loads(r["ground_truth"]), f"data/generated/{split}/images/{doc_id}.png",
                           hashlib.sha256(img).hexdigest()))
    (ROOT / f"data/manifests/{split}.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in recs))
    print(len(recs), "receipts;", "labelled:", dict(Counter(f for r in recs for f in r["fields"] if r["truth"][f])),
          "unlabelled:", dict(Counter(f for r in recs for f in r["fields"] if not r["truth"][f])),
          "left out:", dict(Counter(f for r in recs for f in r["fields_left_out"])))


if __name__ == "__main__":
    main()
