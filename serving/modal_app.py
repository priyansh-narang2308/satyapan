"""Patram 1.5 on Modal. No public URL: the class is called through the Modal SDK with the owner's login
(scripts/pilot.py). The Hugging Face token stays on the laptop; the container gets short-lived download links.
STATUS: the GPU part has not run (the account has no payment method). Kaggle is used instead: scripts/kaggle_run.py."""
import modal

from patram_server import MODEL_ID, REVISION, PatramModel, fetch  # noqa: F401

MODEL_DIR = f"/weights/{REVISION}"
base = modal.Image.debian_slim(python_version="3.12")
image = (base.pip_install("torch==2.10.0", "torchvision", "transformers==4.57.6", "accelerate", "einops", "pillow",
                          "huggingface_hub", "requests").add_local_python_source("patram_server"))
vol = modal.Volume.from_name("patram-weights", create_if_missing=True)
app = modal.App("satyapan-patram", image=image)
download_app = modal.App("satyapan-patram-download")  # CPU only: also works without a payment method


@download_app.function(image=base.pip_install("requests").add_local_python_source("patram_server"),
                       volumes={"/weights": vol}, timeout=3600, max_containers=1)
def download(files: list[dict]) -> list[str]:
    done = fetch(files, MODEL_DIR)
    vol.commit()
    return done


@app.cls(gpu="L4", volumes={"/weights": vol}, scaledown_window=60, timeout=600, startup_timeout=900, max_containers=1)
class Patram:
    @modal.enter()
    def load(self):
        self.m = PatramModel(MODEL_DIR)

    @modal.method()
    def info(self) -> dict:
        return self.m.info()

    @modal.method()
    def chat(self, body: dict) -> dict:
        return self.m.chat(body)
