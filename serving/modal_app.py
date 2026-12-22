"""Patram 1.5 on Modal: Transformers (BF16, greedy), returning per-token logprobs in an OpenAI-style response.

There is no public URL: the class is called through the Modal SDK with the owner's own login (scripts/pilot.py).
The Hugging Face token never leaves the laptop. The laptop resolves short-lived download links for the pinned
revision, and the container fetches those and checks every file's size and sha256.

Input construction follows the official examples/inference_hf.py at the pinned revision: tokenizer chat template
(user turns only; the template rejects system messages), then processor(text=..., images=...).
"""
import base64
import io
import time

import modal

MODEL_ID = "bharatgenai/Patram1.5-7B"
REVISION = "02bef1fe7f87ee19288aacca852a7314567e3d96"
GPU = "L4"  # 24 GB
MODEL_DIR = f"/weights/{REVISION}"

image = (modal.Image.debian_slim(python_version="3.12")
         .pip_install("torch==2.10.0", "torchvision", "transformers==4.57.6", "accelerate", "einops", "pillow",
                      "huggingface_hub", "requests"))
vol = modal.Volume.from_name("patram-weights", create_if_missing=True)
app = modal.App("satyapan-patram", image=image)
download_app = modal.App("satyapan-patram-download")  # CPU only: also works on an account without a payment method


@download_app.function(image=modal.Image.debian_slim(python_version="3.12").pip_install("requests"),
                       volumes={"/weights": vol}, timeout=3600, max_containers=1)
def download(files: list[dict]) -> list[str]:
    """files: [{path, size, sha256 | None, url}] with short-lived links. Existing complete files are kept."""
    import hashlib
    import os
    from concurrent.futures import ThreadPoolExecutor

    import requests

    def get(f):
        dst = os.path.join(MODEL_DIR, f["path"])
        if os.path.exists(dst) and os.path.getsize(dst) == f["size"]:
            return f"kept {f['path']}"
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        h, n = hashlib.sha256(), 0
        with requests.get(f["url"], stream=True, timeout=120) as r, open(dst + ".part", "wb") as out:
            if r.status_code != 200:  # do not raise_for_status: its message would print the signed link
                raise RuntimeError(f"{f['path']}: HTTP {r.status_code}")
            for chunk in r.iter_content(1 << 23):
                out.write(chunk)
                h.update(chunk)
                n += len(chunk)
        if n != f["size"] or (f["sha256"] and h.hexdigest() != f["sha256"]):
            raise RuntimeError(f"{f['path']}: size or sha256 mismatch")
        os.replace(dst + ".part", dst)
        return f"fetched {f['path']} ({n})"
    with ThreadPoolExecutor(4) as ex:
        done = list(ex.map(get, files))
    vol.commit()
    return done


@app.cls(gpu=GPU, volumes={"/weights": vol}, scaledown_window=60, timeout=600, startup_timeout=900, max_containers=1)
class Patram:
    @modal.enter()
    def load(self):
        import torch
        from transformers import AutoModelForImageTextToText, AutoProcessor
        self.torch = torch
        self.processor = AutoProcessor.from_pretrained(MODEL_DIR, trust_remote_code=True, local_files_only=True)
        self.model = AutoModelForImageTextToText.from_pretrained(
            MODEL_DIR, trust_remote_code=True, torch_dtype=torch.bfloat16, device_map="cuda:0",
            local_files_only=True).eval()

    @modal.method()
    def info(self) -> dict:
        import transformers
        return {"model": MODEL_ID, "revision": REVISION, "gpu": self.torch.cuda.get_device_name(0),
                "torch": self.torch.__version__, "transformers": transformers.__version__,
                "gpu_mem_gb": round(self.torch.cuda.memory_allocated() / 1e9, 2)}

    @modal.method()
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
        inputs = self.processor(text=text, return_tensors="pt", **({"images": images} if images else {}))
        inputs = inputs.to(self.model.device)
        limit = int(body.get("max_tokens", 1024))
        with torch.inference_mode():
            out = self.model.generate(**inputs, max_new_tokens=limit, do_sample=False,
                                      output_scores=True, return_dict_in_generate=True)
        n_in = inputs["input_ids"].shape[1]
        seq = out.sequences[0, n_in:]
        lps = [torch.log_softmax(s[0].float(), -1)[t].item() for s, t in zip(out.scores, seq)]
        eos = self.model.generation_config.eos_token_id
        eos = set(eos if isinstance(eos, list) else [eos])
        return {"choices": [{"message": {"role": "assistant",
                                         "content": self.processor.post_process_image_text_to_text(seq[None])[0].strip()},
                             "logprobs": {"content": [{"token": tok.decode([t]), "logprob": lp}
                                                      for t, lp in zip(seq.tolist(), lps)]},
                             "finish_reason": "stop" if seq[-1].item() in eos else "length"}],
                "usage": {"prompt_tokens": n_in, "completion_tokens": len(seq)},
                "latency_s": round(time.time() - t0, 3), "model": MODEL_ID, "revision": REVISION}
