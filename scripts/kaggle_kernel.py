"""Runs inside a private Kaggle notebook (2x T4). Started by scripts/kaggle_run.py; do not run it by hand."""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

START = time.time()
JOB = json.loads(r"""__JOB__""")
DATA = next(Path("/kaggle/input").rglob("satyapan_src")).parent
WORK = Path("/tmp/satyapan")
OUT = Path("/kaggle/working")


def log(*a):
    print(f"[{time.time() - START:6.0f}s]", *a, flush=True)


subprocess.run([sys.executable, "-m", "pip", "install", "-q", "torch==2.10.0", "torchvision", "transformers==4.57.6",
                "accelerate", "einops"], check=True)
log("packages installed")
print(subprocess.run(["nvidia-smi", "-L"], capture_output=True, text=True).stdout)
shutil.copytree(DATA / "satyapan_src", WORK, dirs_exist_ok=True)
os.environ["SATYAPAN_CACHE"] = str(OUT / "raw_cache")
sys.path[:0] = [str(WORK / "src"), str(WORK / "serving")]
from patram_server import PatramModel, fetch, two_gpu_map  # noqa: E402

model_dir = Path("/tmp/patram")
shutil.copytree(DATA / "patram_small", model_dir, dirs_exist_ok=True)


def stored(f) -> bool:
    """Use the private copy of a weight file, after checking its sha256 again."""
    src = next((d / f["path"] for d in Path("/kaggle/input").rglob("patram_weights") if (d / f["path"]).exists()), None)
    if src is None:
        return False
    h = hashlib.sha256()
    with open(src, "rb") as s:
        while chunk := s.read(1 << 24):
            h.update(chunk)
    if h.hexdigest() != f["sha256"]:
        raise RuntimeError(f"{f['path']}: the stored copy does not match the pinned revision")
    (model_dir / f["path"]).symlink_to(src)
    return True


with ThreadPoolExecutor(4) as ex:
    kept = list(ex.map(stored, JOB["files"]))
log(sum(kept), "of", len(kept), "weight files from the private copy")
log(fetch(JOB["files"], str(model_dir)))
model = PatramModel(str(model_dir), device_map=two_gpu_map(), reuse_images=JOB["reuse"])
info = model.info()
log("loaded", info)

from satyapan.evaluate.runner import Runner  # noqa: E402
from satyapan.patram.client import PatramClient  # noqa: E402

calls = 0


def transport(body):
    global calls
    if time.time() - START > JOB["max_seconds"]:
        raise SystemExit("time limit reached; finished documents are kept")
    r = model.chat(body)
    calls += 1
    if calls <= 15 or calls % 20 == 0:
        log(calls, "calls; last", r["latency_s"], "s", r["usage"], repr(r["choices"][0]["message"]["content"][:160]))
    return r


client = PatramClient(transport=transport)
client.provenance.update(serving="kaggle/transformers", reuse_images=JOB["reuse"], **{k: info[k] for k in ("gpu", "torch", "transformers")})
try:
    if JOB["split"] == "deep":
        from satyapan.deep import read_all
        log(read_all(WORK, client, OUT / "results" / "deep.jsonl"), "documents read in depth")
    else:
        log(Runner(WORK, results=OUT / "results").read(JOB["split"], client, JOB["limit"]), "documents read")
except BaseException as e:  # keep finished documents, and make the reason visible in the log
    import traceback
    traceback.print_exc()
    (OUT / "stopped.txt").write_text(f"{type(e).__name__}: {e}")
log(calls, "calls in total", model.stats)
