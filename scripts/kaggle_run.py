"""Read a split with Patram 1.5 in a PRIVATE Kaggle notebook on the owner's account (free 2x T4).

usage: PYTHONPATH=src python scripts/kaggle_run.py --split dev --limit 20 --hours 3
Then:  uvx kaggle kernels status <user>/satyapan-patram-read
       uvx kaggle kernels output <user>/satyapan-patram-read -p <folder>
Uploads our code, synthetic images and the model's small files as a private dataset. The notebook fetches the weights
from the private copy made by scripts/kaggle_weights.py if there is one, otherwise through links that expire. Both are
checked against the sha256 of the pinned revision.
"""
import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "serving"), str(ROOT / "scripts")]
from hf_links import signed_files  # noqa: E402

WEIGHTS = "satyapan-patram-weights"
SLUG_DATA, SLUG_KERNEL = "satyapan-patram-input", "satyapan-patram-read"


def kaggle(*a) -> str:
    r = subprocess.run(["uvx", "kaggle", *a], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f"kaggle {a[0]} {a[1]} failed: {(r.stdout + r.stderr)[-800:]}")
    return r.stdout


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="dev")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--skip", type=int, default=0, help="leave out the first N documents (to continue a cut-off run)")
    ap.add_argument("--hours", type=float, default=3)
    ap.add_argument("--reuse", type=int, default=3, help="images kept computed; 0 = the official single call")
    ap.add_argument("--kernel", default=SLUG_KERNEL, help="notebook name; a new push replaces that notebook's output")
    ap.add_argument("--data", default=SLUG_DATA, help="dataset name; runs that overlap in time need different ones")
    ap.add_argument("--margin", type=int, default=600, help="seconds kept free at the end of the session")
    a = ap.parse_args()
    user = json.loads((Path.home() / ".kaggle/kaggle.json").read_text())["username"]
    ign = shutil.ignore_patterns("__pycache__", ".DS_Store")
    with tempfile.TemporaryDirectory() as t:
        d, k = Path(t) / "data", Path(t) / "kernel"
        src = d / "satyapan_src"
        shutil.copytree(ROOT / "src", src / "src", ignore=ign)
        (src / "serving").mkdir()
        shutil.copy(ROOT / "serving/patram_server.py", src / "serving")
        (src / "data/manifests").mkdir(parents=True)
        man = (ROOT / f"data/manifests/{a.split}.jsonl").read_text().splitlines()[a.skip:][: a.limit]
        (src / f"data/manifests/{a.split}.jsonl").write_text("\n".join(man) + "\n")
        for r in map(json.loads, man):
            assert r["source"] in ("synthetic", "CORD v2 (CC-BY-4.0)"), "only synthetic or openly licensed documents"
            (src / r["image"]).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(ROOT / r["image"], src / r["image"])
        big, small = signed_files()
        for p, b in small.items():
            (d / "patram_small" / p).parent.mkdir(parents=True, exist_ok=True)
            (d / "patram_small" / p).write_bytes(b)
        (d / "dataset-metadata.json").write_text(json.dumps(
            {"id": f"{user}/{a.data}", "title": a.data, "licenses": [{"name": "other"}]}))
        exists = f"{user}/{a.data}" in kaggle("datasets", "list", "-m", "--search", a.data).split()
        print(kaggle("datasets", *(["version", "-m", "update"] if exists else ["create"]), "-p", str(d), "-r", "zip"))
        for _ in range(40):
            time.sleep(6)
            if "ready" in kaggle("datasets", "status", f"{user}/{a.data}"):
                break
        else:
            raise SystemExit("the dataset is still processing; try again")
        k.mkdir()
        try:
            stored = "COMPLETE" in kaggle("kernels", "status", f"{user}/{WEIGHTS}").upper()
        except SystemExit:
            stored = False
        print("weights:", "private copy on Kaggle" if stored else "links that expire")
        job = {"files": big, "split": a.split, "limit": a.limit, "reuse": a.reuse,
               "max_seconds": int(a.hours * 3600) - a.margin}
        (k / "run.py").write_text((ROOT / "scripts/kaggle_kernel.py").read_text().replace("__JOB__", json.dumps(job)))
        (k / "kernel-metadata.json").write_text(json.dumps(
            {"id": f"{user}/{a.kernel}", "title": a.kernel, "code_file": "run.py", "language": "python",
             "kernel_type": "script", "is_private": True, "enable_gpu": True, "enable_internet": True,
             "dataset_sources": [f"{user}/{a.data}"],
             "kernel_sources": [f"{user}/{WEIGHTS}"] if stored else []}))
        out = kaggle("kernels", "push", "-p", str(k), "--accelerator", "NvidiaTeslaT4", "-t", str(int(a.hours * 3600)))
        print(out)
        if "successfully pushed" not in out:  # Kaggle reports a full quota or too many sessions with exit code 0
            raise SystemExit("the notebook was not started")


if __name__ == "__main__":
    main()
