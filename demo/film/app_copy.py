"""Serves the real app on port 8399 for filming. The evidence is the project's own (linked, read only); reviews made while
filming go to a temporary folder, so they never reach results/reviews."""
import os, sys, tempfile
from pathlib import Path
import uvicorn
ROOT = Path(__file__).resolve().parents[2]; sys.path[:0] = [str(ROOT / "src"), str(ROOT)]
from app.server import create_app
from satyapan.evaluate.runner import Runner
tmp = Path(tempfile.mkdtemp(prefix="satyapan-film-")); (tmp / "results").mkdir()
os.symlink(ROOT / "data", tmp / "data")
for n in ("evidence", "frozen.json", "certify", "certify2"):
    if (ROOT / "results" / n).exists(): os.symlink(ROOT / "results" / n, tmp / "results" / n)
uvicorn.run(create_app(Runner(tmp)), port=8399, log_level="warning")
