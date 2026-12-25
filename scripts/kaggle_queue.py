"""Start several Patram runs on Kaggle, two at a time, once the weekly GPU quota has reset.

usage: PYTHONPATH=src python scripts/kaggle_queue.py --after 2026-12-26T05:31 --out <folder>
Each lane is one GPU session after another. A run that already has a notebook is never pushed again, so the queue can be
restarted. Evidence is downloaded when a run ends. Nothing is scored here.
"""
import argparse
import json
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import Thread

ROOT = Path(__file__).resolve().parents[1]
IST = timezone(timedelta(hours=5, minutes=30))
LANES = [
    [("certify2-b", ["--split", "certify2", "--skip", "80", "--hours", "12"])],
    [("cord-val", ["--split", "cord_val", "--limit", "20", "--hours", "1.5"]),
     ("stress", ["--split", "stress", "--hours", "7"]),
     ("deep", ["--split", "deep", "--hours", "0.9", "--margin", "120"]),
     ("heldout", ["--split", "test_heldout", "--hours", "11"])],
]


def log(*a):
    print(datetime.now(IST).strftime("%d %b %H:%M"), *a, flush=True)


def state(ref: str) -> str:
    """none (no such notebook), running, done, failed or unknown (for example, no internet)."""
    r = subprocess.run(["uvx", "kaggle", "kernels", "status", ref], capture_output=True, text=True)
    t = (r.stdout + r.stderr).upper()
    for words, s in ((("COMPLETE",), "done"), (("RUNNING", "QUEUED", "NEW_SCRIPT"), "running"),
                     (("ERROR\"", "CANCEL"), "failed"), (("404", "403", "NOT FOUND", "PERMISSION"), "none")):
        if any(w in t for w in words):
            return s
    return "unknown"


def lane(jobs, user: str, out: Path) -> None:
    for name, args in jobs:
        ref, seen = f"{user}/satyapan-patram-{name}", None
        while (s := state(ref)) not in ("done", "failed"):
            if s == "none":
                r = subprocess.run([sys.executable, "scripts/kaggle_run.py", *args, "--kernel", f"satyapan-patram-{name}",
                                    "--data", f"satyapan-input-{name}"], cwd=ROOT, capture_output=True, text=True)
                log(name, "started" if r.returncode == 0 else "not started, trying again: " + r.stderr.strip()[-160:].split("http")[0])
            elif s != seen:
                log(name, s)
            seen = s
            time.sleep(240)
        log(name, s)
        for _ in range(10):
            subprocess.run(["uvx", "kaggle", "kernels", "output", ref, "-p", str(out / name), "--file-pattern",
                            "^(?!.*raw_cache).*$"], capture_output=True)
            found = list((out / name).rglob("*.jsonl"))
            if found:
                log(name, sum(len(p.read_text().splitlines()) for p in found), "documents downloaded")
                break
            time.sleep(240)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--after", required=True, help="Indian time, for example 2026-12-26T05:31")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    start = datetime.fromisoformat(a.after).replace(tzinfo=IST)
    log("waiting until", start.strftime("%d %b %H:%M"))
    while datetime.now(IST) < start:  # short sleeps, so a laptop that slept through the start continues at once
        time.sleep(60)
    user = json.loads((Path.home() / ".kaggle/kaggle.json").read_text())["username"]
    threads = [Thread(target=lane, args=(j, user, a.out)) for j in LANES]
    for t in threads:
        t.start()
        time.sleep(90)
    for t in threads:
        t.join()
    log("all runs ended")


if __name__ == "__main__":
    main()
