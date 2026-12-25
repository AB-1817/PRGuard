"""Collect what a Kaggle notebook needs into one folder to upload as a private dataset.

Usage: python scripts/package_kaggle.py
Test data, BugsInPy and the audit sheets are deliberately left out.
"""

import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).parents[1]
DATA = ROOT / "data" / "processed"
FILES = ("train.parquet", "val.parquet", "llm_train.jsonl", "llm_val.jsonl")
CODE = ("src", "scripts", "configs", "requirements-train.txt", "pyproject.toml")


def main() -> None:
    out = ROOT / "data" / "kaggle_upload"
    out.mkdir(parents=True, exist_ok=True)
    for name in FILES:
        shutil.copy2(DATA / name, out / name)
    with zipfile.ZipFile(out / "prguard_code.zip", "w", zipfile.ZIP_DEFLATED) as archive:
        for entry in CODE:
            path = ROOT / entry
            for file in sorted(path.rglob("*")) if path.is_dir() else [path]:
                if file.is_file() and "__pycache__" not in file.parts:
                    archive.write(file, file.relative_to(ROOT).as_posix())
    for file in sorted(out.iterdir()):
        print(f"{file.stat().st_size / 2**20:8.1f} MB  {file.name}")


if __name__ == "__main__":
    main()
