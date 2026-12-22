"""Patram 1.5 inference with Transformers (BF16, greedy, per-token logprobs). Shared by the Modal and Kaggle runs.

Inputs are built like the official examples/inference_hf.py at the pinned revision: tokenizer chat template (user turns
only; the template rejects system messages), then processor(text=..., images=...)."""
import base64
import io
import time

MODEL_ID = "bharatgenai/Patram1.5-7B"
REVISION = "02bef1fe7f87ee19288aacca852a7314567e3d96"


def fetch(files: list[dict], model_dir: str) -> list[str]:
    """files: [{path, size, sha256, url}] with short-lived links. Checks size and sha256; keeps complete files."""
    import hashlib
    import os
    from concurrent.futures import ThreadPoolExecutor

    import requests

    def get(f):
        dst = os.path.join(model_dir, f["path"])
        if os.path.exists(dst) and os.path.getsize(dst) == f["size"]:
            return f"kept {f['path']}"
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        h, n = hashlib.sha256(), 0
        with requests.get(f["url"], stream=True, timeout=120) as r, open(dst + ".part", "wb") as out:
            if r.status_code != 200:  # raise_for_status would print the signed link
                raise RuntimeError(f"{f['path']}: HTTP {r.status_code}")
            for chunk in r.iter_content(1 << 23):
                out.write(chunk)
                h.update(chunk)
                n += len(chunk)
        if n != f["size"] or h.hexdigest() != f["sha256"]:
            raise RuntimeError(f"{f['path']}: size or sha256 mismatch")
        os.replace(dst + ".part", dst)
        return f"fetched {f['path']} ({n})"
    with ThreadPoolExecutor(4) as ex:
        return list(ex.map(get, files))


def two_gpu_map(n_layers: int = 32, first: int = 14) -> dict:
    """Vision encoder, adapter and embeddings on GPU 0 with the first layers; the rest on GPU 1."""
    m = {"model.vision_tower": 0, "model.adapter": 0, "model.language_model.embed_tokens": 0,
         "model.language_model.rotary_embs": 0,
         "model.language_model.norm": 1, "lm_head": 1}
    m.update({f"model.language_model.layers.{i}": int(i >= first) for i in range(n_layers)})
    return m


class PatramModel:
    def __init__(self, model_dir: str, device_map="cuda:0"):
        import torch
        from transformers import AutoModelForImageTextToText, AutoProcessor
        self.torch = torch
        self.processor = AutoProcessor.from_pretrained(model_dir, trust_remote_code=True, local_files_only=True)
        self.model = AutoModelForImageTextToText.from_pretrained(
            model_dir, trust_remote_code=True, torch_dtype=torch.bfloat16, device_map=device_map,
            local_files_only=True).eval()

    def info(self) -> dict:
        import transformers
        n = self.torch.cuda.device_count()
        return {"model": MODEL_ID, "revision": REVISION, "gpu": f"{n}x {self.torch.cuda.get_device_name(0)}",
                "torch": self.torch.__version__, "transformers": transformers.__version__,
                "gpu_mem_gb": [round(self.torch.cuda.memory_allocated(i) / 1e9, 2) for i in range(n)]}

    def chat(self, body: dict) -> dict:
        from PIL import Image
        t0, torch, tok = time.time(), self.torch, self.processor.tokenizer
        conv, images = [], []
        for m in body["messages"]:
            parts = [{"type": "text", "text": m["content"]}] if isinstance(m["content"], str) else []
            for c in m["content"] if not isinstance(m["content"], str) else []:
                if c["type"] == "image_url":
                    raw = base64.b64decode(c["image_url"]["url"].split(",", 1)[1])
                    images.append(Image.open(io.BytesIO(raw)).convert("RGB"))
                    parts.append({"type": "image"})
                else:
                    parts.append({"type": "text", "text": c["text"]})
            conv.append({"role": m["role"], "content": parts})
        text = tok.apply_chat_template(conv, tokenize=False, add_generation_prompt=True)
        inputs = self.processor(text=text, return_tensors="pt", **({"images": images} if images else {})).to("cuda:0")
        with torch.inference_mode():
            out = self.model.generate(**inputs, max_new_tokens=int(body.get("max_tokens", 1024)), do_sample=False,
                                      output_scores=True, return_dict_in_generate=True)
        n_in = inputs["input_ids"].shape[1]
        seq = out.sequences[0, n_in:].tolist()
        lps = [torch.log_softmax(s[0].float(), -1)[t].item() for s, t in zip(out.scores, seq)]
        eos = self.model.generation_config.eos_token_id
        text = self.processor.post_process_image_text_to_text(out.sequences[:, n_in:])[0].strip()
        return {"choices": [{"message": {"role": "assistant", "content": text},
                             "logprobs": {"content": [{"token": tok.decode([t]), "logprob": lp}
                                                      for t, lp in zip(seq, lps)]},
                             "finish_reason": "stop" if seq[-1] in (eos if isinstance(eos, list) else [eos]) else "length"}],
                "usage": {"prompt_tokens": n_in, "completion_tokens": len(seq)},
                "latency_s": round(time.time() - t0, 3), "model": MODEL_ID, "revision": REVISION}
