"""Keep a PRIVATE copy of the pinned Patram weights as the output of a CPU notebook on the owner's Kaggle account.

usage: python scripts/kaggle_weights.py
GPU runs then mount it (scripts/kaggle_run.py does so once it is complete). Links to the weights last about an hour, but
the wait for a GPU can be longer. Uses no GPU hours. Every file is checked against the sha256 of the pinned revision.
The model is Apache 2.0; LICENSE and NOTICE are kept beside it.
"""
import base64
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "serving"), str(ROOT / "scripts")]
from kaggle_run import WEIGHTS, kaggle  # noqa: E402

RUN = '''import base64, hashlib, inspect, json
from pathlib import Path
%s
JOB = json.loads(r"""%s""")
out = Path("/kaggle/working/patram_weights")
out.mkdir()
for p, b in JOB["notices"].items():
    (out / p).write_bytes(base64.b64decode(b))
print(fetch(JOB["files"], str(out)), flush=True)
'''


def main() -> None:
    import inspect

    from hf_links import signed_files
    from patram_server import fetch
    user = json.loads((Path.home() / ".kaggle/kaggle.json").read_text())["username"]
    big, small = signed_files()
    job = {"files": big, "notices": {p: base64.b64encode(small[p]).decode() for p in ("LICENSE", "NOTICE")}}
    with tempfile.TemporaryDirectory() as t:
        (Path(t) / "run.py").write_text(RUN % (inspect.getsource(fetch), json.dumps(job)))
        (Path(t) / "kernel-metadata.json").write_text(json.dumps(
            {"id": f"{user}/{WEIGHTS}", "title": WEIGHTS, "code_file": "run.py", "language": "python",
             "kernel_type": "script", "is_private": True, "enable_gpu": False, "enable_internet": True}))
        out = kaggle("kernels", "push", "-p", t)
    print(out)
    if "successfully pushed" not in out:
        raise SystemExit("the notebook was not started")


if __name__ == "__main__":
    main()
