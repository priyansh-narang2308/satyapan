"""Patram 1.5 on Modal: Transformers (BF16, greedy) behind a minimal OpenAI-compatible
/v1/chat/completions route that also returns per-token logprobs.

Setup (once):  modal secret create huggingface HF_TOKEN=<your token with Patram access>
Deploy:        modal deploy serving/modal_app.py      → prints the URL; export PATRAM_URL=<url>
Download only: modal run serving/modal_app.py::download

VERIFY-ON-ACCESS: the processor/chat-template call in `_build_inputs` follows the standard
Transformers image-text-to-text convention. Confirm it against examples/hf_examples.py at the pinned
revision before the first evaluation run, and log the result in docs/EXPERIMENTS.md.
"""
import base64
import io
import time

import modal

MODEL_ID = "bharatgenai/Patram1.5-7B"
REVISION = "02bef1fe7f87ee19288aacca852a7314567e3d96"
GPU = "L4"  # 24 GB; fallback "A10G"

image = (modal.Image.debian_slim(python_version="3.12")
         .pip_install("torch==2.10.0", "torchvision", "transformers==4.57.6", "accelerate", "einops", "pillow",
                      "huggingface_hub", "fastapi[standard]"))
vol = modal.Volume.from_name("patram-weights", create_if_missing=True)
app = modal.App("satyapan-patram", image=image)
MODEL_DIR = "/weights/Patram1.5-7B"


@app.function(volumes={"/weights": vol}, secrets=[modal.Secret.from_name("huggingface")], timeout=3600)
def download():
    import os
    from huggingface_hub import snapshot_download
    snapshot_download(MODEL_ID, revision=REVISION, local_dir=MODEL_DIR, token=os.environ["HF_TOKEN"])
    vol.commit()


@app.cls(gpu=GPU, volumes={"/weights": vol}, scaledown_window=300, timeout=900, max_containers=1)
@modal.concurrent(max_inputs=1)
class Patram:
    @modal.enter()
    def load(self):
        import torch
        from transformers import AutoModelForImageTextToText, AutoProcessor
        self.torch = torch
        self.processor = AutoProcessor.from_pretrained(MODEL_DIR, trust_remote_code=True)
        self.model = AutoModelForImageTextToText.from_pretrained(
            MODEL_DIR, trust_remote_code=True, torch_dtype=torch.bfloat16, device_map="cuda:0").eval()

    def _build_inputs(self, messages):
        from PIL import Image
        conv, images = [], []
        for m in messages:
            content = m["content"]
            if isinstance(content, str):
                conv.append({"role": m["role"], "content": [{"type": "text", "text": content}]})
                continue
            parts = []
            for c in content:
                if c["type"] == "image_url":
                    b64 = c["image_url"]["url"].split(",", 1)[1]
                    img = Image.open(io.BytesIO(base64.b64decode(b64))).convert("RGB")
                    images.append(img)
                    parts.append({"type": "image", "image": img})
                else:
                    parts.append({"type": "text", "text": c["text"]})
            conv.append({"role": m["role"], "content": parts})
        return self.processor.apply_chat_template(conv, add_generation_prompt=True, tokenize=True,
                                                  return_dict=True, return_tensors="pt").to(self.model.device)

    @modal.fastapi_endpoint(method="POST", label="patram-chat")
    def chat(self, body: dict):
        t0 = time.time()
        inputs = self._build_inputs(body["messages"])
        with self.torch.inference_mode():
            out = self.model.generate(**inputs, max_new_tokens=int(body.get("max_tokens", 1024)), do_sample=False,
                                      output_scores=True, return_dict_in_generate=True)
        n_in = inputs["input_ids"].shape[1]
        seq = out.sequences[0, n_in:]
        logprobs = []
        for step, tok in enumerate(seq.tolist()):
            lp = self.torch.log_softmax(out.scores[step][0].float(), dim=-1)
            logprobs.append({"token": self.processor.tokenizer.decode([tok]), "logprob": float(lp[tok])})
        text = self.processor.tokenizer.decode(seq, skip_special_tokens=True)
        return {"choices": [{"message": {"role": "assistant", "content": text},
                             "logprobs": {"content": logprobs}, "finish_reason": "stop"}],
                "usage": {"prompt_tokens": n_in, "completion_tokens": len(seq)},
                "latency_s": round(time.time() - t0, 3), "model": MODEL_ID, "revision": REVISION}
