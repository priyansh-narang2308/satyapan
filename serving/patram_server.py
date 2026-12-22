"""Patram 1.5 inference with Transformers (BF16, greedy, per-token logprobs). Shared by the Modal and Kaggle runs.

Inputs are built like the official examples/inference_hf.py at the pinned revision: tokenizer chat template (user turns
only; the template rejects system messages), then processor(text=..., images=...).

Image reuse: the template puts the image before the question, so all prompts about one image share their tokens up to
the last visual token. That part is computed once and its key/value cache is kept. Visual tokens attend only to each
other and to earlier tokens, so the split does not change the calculation, but rounding in BF16 can differ.
scripts/check_reuse.py tests it on a tiny random model; scripts/compare_reads.py compares answers of two real runs."""
import base64
import hashlib
import io
import time
from collections import OrderedDict

MODEL_ID = "bharatgenai/Patram1.5-7B"
REVISION = "02bef1fe7f87ee19288aacca852a7314567e3d96"


def fetch(files: list[dict], model_dir: str) -> list[str]:
    """files: [{path, size, sha256, url}] with short-lived links. Checks size and sha256; keeps complete files."""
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
    def __init__(self, model_dir: str, device_map="cuda:0", reuse_images: int = 0):
        """reuse_images: how many images to keep computed (0 = the official single call). The pipeline alternates
        between two crops in its re-read step, so 3 is enough. One page takes about 1 GB of GPU memory."""
        import torch
        from transformers import AutoModelForImageTextToText, AutoProcessor
        self.torch = torch
        self.processor = AutoProcessor.from_pretrained(model_dir, trust_remote_code=True, local_files_only=True)
        self.model = AutoModelForImageTextToText.from_pretrained(
            model_dir, trust_remote_code=True, torch_dtype=torch.bfloat16, device_map=device_map,
            local_files_only=True).eval()
        self._setup(reuse_images)

    def _setup(self, reuse_images: int) -> None:
        self.reuse_images, self.prefixes = reuse_images, OrderedDict()
        self.stats = {"image_passes": 0, "image_reused": 0}

    def _prefix(self, inputs, images_key: str):
        """(key, cache, length) of the prompt up to its last visual token, computed on the first use."""
        torch = self.torch
        n = int(inputs["token_type_ids"][0].nonzero().max()) + 1
        key = (images_key, hashlib.sha256(str(inputs["input_ids"][0, :n].tolist()).encode()).hexdigest())
        if key in self.prefixes:
            self.prefixes.move_to_end(key)
            self.stats["image_reused"] += 1
            return key, self.prefixes[key], n
        while len(self.prefixes) >= self.reuse_images:
            self.prefixes.popitem(last=False)
        first = {k: v[:, :n] if k in ("input_ids", "attention_mask", "token_type_ids") else v for k, v in inputs.items()}
        with torch.inference_mode():
            cache = self.model(**first, use_cache=True, logits_to_keep=1).past_key_values
        assert cache.get_seq_length() == n
        self.prefixes[key] = cache
        self.stats["image_passes"] += 1
        return key, cache, n

    def _generate(self, inputs, images_key: str | None, limit: int):
        kw = dict(max_new_tokens=limit, do_sample=False, output_scores=True, return_dict_in_generate=True)
        if not (self.reuse_images and images_key):
            with self.torch.inference_mode():
                return self.model.generate(**inputs, **kw)
        key, cache, n = self._prefix(inputs, images_key)
        try:
            # token_type_ids is left out on purpose: the rest of the prompt is text, which uses the plain causal mask.
            with self.torch.inference_mode():
                out = self.model.generate(input_ids=inputs["input_ids"], attention_mask=inputs["attention_mask"],
                                          past_key_values=cache, **kw)
            cache.crop(n)  # forget the question and the answer
        except BaseException:
            self.prefixes.pop(key, None)  # never reuse a half-written cache
            raise
        return out

    def info(self) -> dict:
        import transformers
        n = self.torch.cuda.device_count()
        return {"model": MODEL_ID, "revision": REVISION, "gpu": f"{n}x {self.torch.cuda.get_device_name(0)}",
                "torch": self.torch.__version__, "transformers": transformers.__version__,
                "gpu_mem_gb": [round(self.torch.cuda.memory_allocated(i) / 1e9, 2) for i in range(n)]}

    def chat(self, body: dict) -> dict:
        from PIL import Image
        t0, torch, tok = time.time(), self.torch, self.processor.tokenizer
        conv, images, digest = [], [], hashlib.sha256()
        for m in body["messages"]:
            parts = [{"type": "text", "text": m["content"]}] if isinstance(m["content"], str) else []
            for c in m["content"] if not isinstance(m["content"], str) else []:
                if c["type"] == "image_url":
                    raw = base64.b64decode(c["image_url"]["url"].split(",", 1)[1])
                    digest.update(hashlib.sha256(raw).digest())
                    images.append(Image.open(io.BytesIO(raw)).convert("RGB"))
                    parts.append({"type": "image"})
                else:
                    parts.append({"type": "text", "text": c["text"]})
            conv.append({"role": m["role"], "content": parts})
        text = tok.apply_chat_template(conv, tokenize=False, add_generation_prompt=True)
        inputs = self.processor(text=text, return_tensors="pt", **({"images": images} if images else {}))
        inputs = inputs.to(self.model.get_input_embeddings().weight.device)
        out = self._generate(inputs, digest.hexdigest() if images else None, int(body.get("max_tokens", 1024)))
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
