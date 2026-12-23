"""Upload a folder built by deploy/space.py to a static Hugging Face Space. usage: see deploy/space.py"""
import sys

from huggingface_hub import HfApi

folder, repo = sys.argv[1:]
api = HfApi()
api.create_repo(repo, repo_type="space", space_sdk="static", exist_ok=True)
api.upload_folder(repo_id=repo, repo_type="space", folder_path=folder, commit_message="Satyapan review desk", delete_patterns="*")
print(f"https://huggingface.co/spaces/{repo}")
