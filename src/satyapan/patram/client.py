"""Patram 1.5 client: OpenAI-compatible endpoint (vLLM or our Transformers server) + on-disk response cache.

The cache key is sha256(image bytes, or a stable name for an image we derive) + prompt id/version + prompt text + model revision + decoding params.
With the cache populated, the whole evaluation re-runs with no GPU and gives byte-identical results.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import time
from dataclasses import dataclass
from pathlib import Path

import httpx

MODEL_ID = "bharatgenai/Patram1.5-7B"
MODEL_REVISION = "02bef1fe7f87ee19288aacca852a7314567e3d96"
DECODING = {"temperature": 0.0, "max_tokens": 1024, "logprobs": True, "top_logprobs": 3}
ROOT = Path(__file__).resolve().parents[3]
CACHE_DIR = Path(os.environ.get("SATYAPAN_CACHE", ROOT / "results" / "raw_cache"))

# Patram's chat template accepts only alternating user/assistant turns and raises on a system message, so we send
# none. Instructions printed on a page are handled by our own gates (policy.gates), not by asking the model nicely.


@dataclass
class PatramResponse:
    text: str
    token_logprobs: list[float] | None
    tokens: list[str] | None
    latency_s: float
    cached: bool
    key: str


class PatramClient:
    def __init__(self, url: str | None = None, api_key: str | None = None, offline: bool = False,
                 served_name: str = "patram", timeout: float = 180.0, transport=None,
                 cache_dir: Path | None = None):
        """transport: optional callable body -> response dict, used instead of HTTP (see scripts/pilot.py).
        cache_dir: where answers are kept, if not with the evaluation results."""
        self.url = (url or os.environ.get("PATRAM_URL", "")).rstrip("/")
        self.api_key = api_key or os.environ.get("PATRAM_API_KEY", "none")
        self.offline = offline or not (self.url or transport)
        self.transport = transport
        self.served_name = served_name
        self.http = httpx.Client(timeout=timeout)
        self.provenance = {"model": MODEL_ID, "revision": MODEL_REVISION, "decoding": DECODING}
        self.cache_dir = cache_dir or CACHE_DIR
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _key(image_bytes: list[bytes], prompt_id: str, prompt: str, params: dict) -> str:
        h = hashlib.sha256()
        for b in image_bytes:
            h.update(hashlib.sha256(b).digest())
        h.update(json.dumps({"p": prompt_id, "t": prompt, "rev": MODEL_REVISION, "d": params}, sort_keys=True).encode())
        return h.hexdigest()

    def ask(self, images: list[bytes], prompt: str, prompt_id: str, max_tokens: int | None = None,
            image_ids: list[str] | None = None, history: list[tuple[str, str]] | None = None) -> PatramResponse:
        """image_ids: stable names for images we derive ourselves. The same crop encodes to different PNG bytes on
        different machines, so keying it by its bytes would lose the cache when moving from the GPU host.
        history: earlier (question, answer) pairs about the same images, for a follow-up question."""
        params = dict(DECODING, max_tokens=max_tokens or DECODING["max_tokens"])
        asked = json.dumps([*history, prompt]) if history else prompt  # without history the key is unchanged
        key = self._key([i.encode() for i in image_ids] if image_ids else images, prompt_id, asked, params)
        path = self.cache_dir / key[:2] / f"{key}.json"
        if path.exists():
            d = json.loads(path.read_text())
            return PatramResponse(d["text"], d.get("token_logprobs"), d.get("tokens"), d["latency_s"], True, key)
        if self.offline:
            raise LookupError(f"cache miss for {prompt_id} (offline; set PATRAM_URL to run live)")
        messages: list[dict] = []
        for question, answer in [*(history or []), (prompt, None)]:
            messages.append({"role": "user", "content": [{"type": "text", "text": question}]})
            if answer is not None:
                messages.append({"role": "assistant", "content": answer})
        messages[0]["content"] = [
            {"type": "image_url", "image_url": {"url": "data:image/png;base64," + base64.b64encode(b).decode()}}
            for b in images] + messages[0]["content"]
        body = {"model": self.served_name, "messages": messages, **params}
        t0 = time.time()
        for attempt in range(4):
            if self.transport:
                data = self.transport(body)
                break
            try:
                r = self.http.post(self.url + os.environ.get("PATRAM_CHAT_PATH", "/v1/chat/completions"), json=body,
                                   headers={"Authorization": f"Bearer {self.api_key}"})
                r.raise_for_status()
                data = r.json()
                break
            except (httpx.HTTPError,) as e:
                if attempt == 3:
                    raise
                time.sleep(2 ** attempt * 3)
        dt = time.time() - t0
        ch = data["choices"][0]
        lp = (ch.get("logprobs") or {}).get("content") or []
        rec = {"text": ch["message"]["content"], "token_logprobs": [t["logprob"] for t in lp] or None,
               "tokens": [t["token"] for t in lp] or None, "latency_s": round(dt, 3), "prompt_id": prompt_id,
               "model_revision": MODEL_REVISION, "params": params,
               "finish_reason": ch.get("finish_reason"), "usage": data.get("usage")}
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(rec))
        return PatramResponse(rec["text"], rec["token_logprobs"], rec["tokens"], dt, False, key)
