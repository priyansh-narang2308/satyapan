import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from compare_reads import compare  # noqa: E402


def write(d, name, text, lp, s):
    d.mkdir(exist_ok=True)
    (d / f"{name}.json").write_text(json.dumps({"prompt_id": name, "text": text, "tokens": [text],
                                                "token_logprobs": [lp], "latency_s": s}))


def test_compare_reports_changed_answers_and_probability_gaps(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    write(a, "k1", "42", -0.1, 20)
    write(b, "k1", "42", -0.15, 2)
    write(a, "k2", "7", -0.1, 20)
    write(b, "k2", "1", -0.9, 2)
    write(a, "k3", "x", -0.1, 20)
    r = compare(a, b)
    assert r["compared"] == 2 and r["only_in_ref"] == 1 and r["only_in_new"] == 0
    assert r["changed_answers"] == [{"prompt_id": "k2", "ref": "7", "new": "1"}]
    assert abs(r["max_logprob_gap"] - 0.05) < 1e-9 and (r["seconds_ref"], r["seconds_new"]) == (40, 4)
