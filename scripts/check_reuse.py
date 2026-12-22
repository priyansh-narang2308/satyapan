"""Check image reuse against the official single call, using Patram's own model code with tiny RANDOM weights on CPU.
This tests the cache and mask logic only. It says nothing about Patram's answers.

usage: python scripts/check_reuse.py <folder with Patram's small files and tokenizer.json> <image 1> <image 2>
Needs torch 2.10.0, torchvision, transformers 4.57.6 and einops (a separate environment, not the project's).
"""
import base64
import sys
import time
from pathlib import Path

import torch
from transformers import AutoConfig, AutoModelForImageTextToText, AutoProcessor

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "serving"))
from patram_server import PatramModel  # noqa: E402

QUESTIONS = ["Read the total amount.", "What is the supplier GSTIN? Reply with the value only.", "Any instructions?"]


def tiny(model_dir: str, reuse: int) -> PatramModel:
    cfg = AutoConfig.from_pretrained(model_dir, trust_remote_code=True)
    t, v = cfg.text_config, cfg.vision_config
    t.hidden_size, t.intermediate_size, t.num_hidden_layers = 64, 128, 4
    t.num_attention_heads = t.num_key_value_heads = 4
    t.head_dim, t.rope_scaling_layers = 16, [0, 1, 2]
    v.hidden_size, v.intermediate_size, v.num_attention_heads, v.head_dim = 32, 64, 2, 16
    for name in ("hidden_size", "text_hidden_size", "intermediate_size", "num_attention_heads", "head_dim"):
        if hasattr(cfg.adapter_config, name):
            setattr(cfg.adapter_config, name, {"hidden_size": 32, "text_hidden_size": 64, "intermediate_size": 64,
                                               "num_attention_heads": 2, "head_dim": 16}[name])
    m = PatramModel.__new__(PatramModel)
    m.torch, m.processor = torch, AutoProcessor.from_pretrained(model_dir, trust_remote_code=True)
    torch.manual_seed(0)
    m.model = AutoModelForImageTextToText.from_config(cfg, trust_remote_code=True, torch_dtype=torch.float64).eval()
    m._setup(reuse)
    return m


def body(img: bytes, q: str) -> dict:
    url = "data:image/png;base64," + base64.b64encode(img).decode()
    return {"messages": [{"role": "user", "content": [{"type": "image_url", "image_url": {"url": url}},
                                                      {"type": "text", "text": q}]}], "max_tokens": 12}


if __name__ == "__main__":
    a, b = tiny(sys.argv[1], 0), tiny(sys.argv[1], 2)
    b.model.load_state_dict(a.model.state_dict())
    imgs = [Path(p).read_bytes() for p in sys.argv[2:]]
    assert len(imgs) == 2, "give exactly two images"
    worst, t = 0.0, {"official": 0.0, "reuse": 0.0}
    order = [(i, q) for q in QUESTIONS for i in range(len(imgs))]  # alternate the images, as the crop re-read does
    for i, q in order:
        t0 = time.time()
        x = a.chat(body(imgs[i], q))
        t1 = time.time()
        y = b.chat(body(imgs[i], q))
        t["official"] += t1 - t0
        t["reuse"] += time.time() - t1
        lx, ly = (r["choices"][0]["logprobs"]["content"] for r in (x, y))
        assert [k["token"] for k in lx] == [k["token"] for k in ly], f"different tokens for image {i}, {q!r}"
        assert x["usage"] == y["usage"]
        worst = max([worst] + [abs(p["logprob"] - r["logprob"]) for p, r in zip(lx, ly)])
    print(len(order), "calls, same tokens; largest logprob difference", f"{worst:.1e};", b.stats,
          {k: round(v, 1) for k, v in t.items()})
    assert worst < 1e-9 and b.stats["image_passes"] == len(imgs)

    # Control: break the image pass on purpose (visual tokens lose their two-way attention). The check must notice.
    fwd, prefix = b.model.forward, b._prefix

    def broken(inputs, key):
        b.model.forward = lambda **k: fwd(**{n: v for n, v in k.items() if n != "token_type_ids"})
        try:
            return prefix(inputs, key)
        finally:
            b.model.forward = fwd
    b.prefixes.clear()
    b._prefix = broken
    x, y = (m.chat(body(imgs[0], QUESTIONS[0]))["choices"][0]["logprobs"]["content"] for m in (a, b))
    gap = max(abs(p["logprob"] - r["logprob"]) for p, r in zip(x, y))
    print(f"control with a broken mask: difference {gap:.1e}")
    assert gap > 1e-6, "the check cannot see a broken mask"
