"""Run Patram 1.5 on Modal over the first N documents of a split and store the evidence.

usage: PYTHONPATH=src python scripts/pilot.py --download              copy the weights to a Modal volume (CPU only)
       PYTHONPATH=src python scripts/pilot.py --split dev --limit 20 --max-usd 3

Spending guard: elapsed GPU session time × a deliberately high hourly rate. The run stops before the next call once
the estimate reaches --max-usd. The app is ephemeral, so the GPU is released when this script ends for any reason.
"""
import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "serving"), str(ROOT / "scripts")]
import modal_app as M  # noqa: E402
from hf_links import signed_files  # noqa: E402

RATE = 1.20  # $/h: L4 $0.80 plus CPU and memory, rounded up (rates read from `modal billing rates`, 22 Dec 2026)


def download() -> None:
    import io
    big, small = signed_files()
    with M.vol.batch_upload(force=True) as b:
        for path, body in small.items():
            b.put_file(io.BytesIO(body), f"/{M.REVISION}/{path}")
    print(f"{len(small)} small files uploaded; fetching {len(big)} large ones", flush=True)
    with M.download_app.run():
        print("\n".join(M.download.remote(big)))


class OverBudget(SystemExit):
    pass


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--download", action="store_true")
    ap.add_argument("--split", default="dev")
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--max-usd", type=float, default=3.0)
    a = ap.parse_args()
    if a.download:
        return download()
    from satyapan.evaluate.runner import Runner
    from satyapan.patram.client import PatramClient
    with M.app.run():
        t0, calls = time.time(), 0
        model = M.Patram()
        info = model.info.remote()
        print(json.dumps(info), f"cold start {time.time() - t0:.0f}s", flush=True)

        def transport(body):
            nonlocal calls
            usd = (time.time() - t0) / 3600 * RATE
            if usd >= a.max_usd:
                raise OverBudget(f"stopped at the spending guard: about ${usd:.2f} after {calls} calls")
            calls += 1
            r = model.chat.remote(body)
            if calls % 20 == 0:
                print(f"{calls} calls, {time.time() - t0:.0f}s, about ${usd:.2f}", flush=True)
            return r
        client = PatramClient(transport=transport)
        client.provenance.update(serving="modal/transformers", **{k: info[k] for k in ("gpu", "torch", "transformers")})
        try:
            n = Runner().read(a.split, client, a.limit)
            print(f"{n} documents read")
        finally:
            s = time.time() - t0
            print(f"{calls} calls, {s:.0f}s, about ${s / 3600 * RATE:.2f} (upper estimate)", flush=True)


if __name__ == "__main__":
    main()
