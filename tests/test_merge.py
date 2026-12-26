"""Joining evidence from several runs. Uses labelled stand-in evidence; no number here says anything about Patram."""
import json
import sys
from pathlib import Path

import pytest

from satyapan.evaluate.runner import Runner

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from merge_evidence import merge  # noqa: E402

DOUBLE = {"model": "test-double", "revision": "none"}


def line(i, sha=None, source=DOUBLE, prompt="v1"):
    return json.dumps({"source": source, "prompt_version": prompt, "evidence": {"doc_id": f"d{i}", "sha256": sha or f"h{i}"}})


@pytest.fixture
def run(tmp_path):
    (tmp_path / "data/manifests").mkdir(parents=True)
    (tmp_path / "data/manifests/x.jsonl").write_text("".join(json.dumps({"doc_id": f"d{i}", "sha256": f"h{i}"}) + "\n" for i in range(4)))
    return Runner(tmp_path, expected_source=DOUBLE)


def parts(run, *groups):
    out = []
    for k, g in enumerate(groups):
        out.append(run.root / f"part{k}.jsonl")
        out[-1].write_text("".join(x + "\n" for x in g))
    return out


def test_joins_in_manifest_order_without_changing_a_line(run):
    assert merge(run, "x", parts(run, [line(3), line(2)], [line(0), line(1)])) == 4
    assert run.evidence_path("x").read_text().splitlines() == [line(i) for i in range(4)]


@pytest.mark.parametrize("second, message", [
    ([line(2)], "1 of 4 documents are missing"),
    ([line(2), line(3), line(1)], "read twice"),
    ([line(2), line(3), line(9)], "not in the x manifest"),
    ([line(2), line(3, sha="other")], "different image"),
    ([line(2), line(3, prompt="v2")], "different prompts"),
    ([line(2), line(3, source={**DOUBLE, "gpu": "other"})], "different prompts, settings or hardware"),
    ([line(2), line(3, source={"model": "another", "revision": "none"})], "refusing evidence"),
])
def test_refuses_and_writes_nothing(run, second, message):
    with pytest.raises(SystemExit, match=message):
        merge(run, "x", parts(run, [line(0), line(1)], second))
    assert not run.evidence_path("x").exists()


def test_never_overwrites(run):
    p = parts(run, [line(i) for i in range(4)])
    merge(run, "x", p)
    with pytest.raises(SystemExit, match="already exists"):
        merge(run, "x", p)
