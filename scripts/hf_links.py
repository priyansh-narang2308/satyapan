"""Short-lived download links for the pinned Patram revision. The Hugging Face token never leaves this machine."""
from pathlib import Path

import httpx

from patram_server import MODEL_ID, REVISION


def signed_files() -> tuple[list[dict], dict[str, bytes]]:
    """(large files as links with sha256, small files as bytes)"""
    token = (Path.home() / ".cache/huggingface/token").read_text().strip()
    base, big, small = f"https://huggingface.co/{MODEL_ID}/resolve/{REVISION}", [], {}
    with httpx.Client(headers={"Authorization": f"Bearer {token}"}, timeout=60) as c:
        tree = c.get(f"https://huggingface.co/api/models/{MODEL_ID}/tree/{REVISION}?recursive=true").json()
        for f in tree:
            p = f["path"]
            if f["type"] != "file" or p.startswith(("assets/", "examples/", "vllm_patch/", ".git")):
                continue
            if f.get("lfs"):
                big.append({"path": p, "size": f["size"], "sha256": f["lfs"]["oid"],
                            "url": c.head(f"{base}/{p}").headers["location"]})
            else:
                small[p] = c.get(f"{base}/{p}", follow_redirects=True).content
                assert len(small[p]) == f["size"], p
    return big, small
