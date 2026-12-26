"""The private weight copy is used only if its sha256 matches. Runs the real `stored` code on tiny stand-in files."""
import hashlib
from pathlib import Path

import pytest

SRC = (Path(__file__).resolve().parents[1] / "scripts/kaggle_kernel.py").read_text()


def stored(tmp_path):
    code = SRC[SRC.index("def stored"):SRC.index("with ThreadPoolExecutor")].replace("/kaggle/input", str(tmp_path / "input"))
    (tmp_path / "model").mkdir()
    ns = {"Path": Path, "hashlib": hashlib, "model_dir": tmp_path / "model"}
    exec(code, ns)
    return ns["stored"]


def test_uses_a_matching_copy_and_refuses_a_different_one(tmp_path):
    d = tmp_path / "input/some/where/patram_weights"
    d.mkdir(parents=True)
    (d / "a.bin").write_bytes(b"weights")
    f = stored(tmp_path)
    assert f({"path": "a.bin", "sha256": hashlib.sha256(b"weights").hexdigest()}) is True
    assert (tmp_path / "model/a.bin").read_bytes() == b"weights"
    assert f({"path": "missing.bin", "sha256": "0"}) is False
    with pytest.raises(RuntimeError, match="does not match"):
        f({"path": "a.bin", "sha256": "0" * 64})
