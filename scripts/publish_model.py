"""Publish a model to Hugging Face. Public and hard to take back: run it only on purpose.

First log in once: uv run --no-sync hf auth login   (paste a token with write access)

Usage:
  uv run --no-sync python scripts/publish_model.py detector --folder runs/bce-both-window/export
  uv run --no-sync python scripts/publish_model.py reviewer --folder FOLDER_WITH_THE_GGUF
Add --yes to upload; without it, the script only lists what would be sent. It prints the settings
that pin the uploaded version in configs/runtime.yaml.
"""

import argparse
import json
import shutil
import tempfile
from pathlib import Path

ROOT = Path(__file__).parents[1]
USER = "AB1817"
FILES = {
    "detector": ("detector.json", "tokenizer.json"),
    "reviewer": ("model-q4_k_m.gguf",),
}
HEADINGS = {"detector": "## PRGuard bug detector", "reviewer": "## PRGuard review model"}
FRONT = {
    "detector": "base_model: microsoft/unixcoder-base",
    "reviewer": "base_model: Qwen/Qwen2.5-Coder-1.5B-Instruct",
}


def card(kind: str, text: str) -> str:
    """The model's section of docs/MODEL_CARDS.md as a Hugging Face card."""
    section = text.split(HEADINGS[kind], 1)[1].split("\n## ", 1)[0].strip()
    if "TBD" in section:
        raise SystemExit("docs/MODEL_CARDS.md still says TBD for this model; fill it in first")
    title = HEADINGS[kind].removeprefix("## ")
    return f"---\nlicense: apache-2.0\n{FRONT[kind]}\n---\n\n# {title}\n\n{section}\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kind", choices=FILES)
    parser.add_argument("--folder", type=Path, required=True)
    parser.add_argument("--yes", action="store_true")
    args = parser.parse_args()
    readme = card(args.kind, (ROOT / "docs" / "MODEL_CARDS.md").read_text(encoding="utf-8"))
    names = list(FILES[args.kind])
    if args.kind == "detector":
        info = json.loads((args.folder / "detector.json").read_text(encoding="utf-8"))
        names.append(info["model_file"])
    files = [args.folder / name for name in names]
    missing = [str(path) for path in files if not path.is_file()]
    if missing:
        raise SystemExit(f"missing: {missing}")
    repo = f"{USER}/prguard-{args.kind}"
    for path in files:
        print(f"{path.stat().st_size / 2**20:8.1f} MB  {path.name}")
    if not args.yes:
        print(
            f"\n{readme}\nNothing sent. Add --yes to publish this to {repo}, visible to everyone."
        )
        return

    from huggingface_hub import HfApi

    api = HfApi()
    api.create_repo(repo, exist_ok=True)
    with tempfile.TemporaryDirectory() as directory:
        for path in files:
            shutil.copy2(path, directory)
        (Path(directory) / "README.md").write_text(readme, encoding="utf-8", newline="\n")
        commit = api.upload_folder(repo_id=repo, folder_path=directory, commit_message="Release")
    prefix = {"detector": "detector", "reviewer": "llm"}[args.kind]
    print("\nPublished. In configs/runtime.yaml and src/prguard/config.py set:")
    print(f"{prefix}_repo: {repo}")
    print(f"{prefix}_revision: {commit.oid}")
    if args.kind == "reviewer":
        print("llm_file: model-q4_k_m.gguf")


if __name__ == "__main__":
    main()
