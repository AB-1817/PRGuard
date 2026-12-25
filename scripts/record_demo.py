"""Run real reviews on small example pull requests and save them for the demo site.

The examples are written for this project. Whatever the models and tests say is recorded,
including misses and wrong fixes. Needs Docker.

Usage: python scripts/record_demo.py [--model M.gguf] [--detector DIR]
"""

import argparse
import difflib
import json
import platform
import subprocess
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).parents[1]

EXAMPLES = [
    {
        "name": "sum-skips-first",
        "title": "A refactor that skips the first item",
        "path": "stats.py",
        "base": "def total(values):\n    result = 0\n    for value in values:\n"
        "        result += value\n    return result\n",
        "head": "def total(values):\n    result = 0\n    for i in range(1, len(values)):\n"
        "        result += values[i]\n    return result\n",
        "test": "from stats import total\n\n\ndef test_total():\n"
        "    assert total([1, 2, 3]) == 6\n",
    },
    {
        "name": "age-boundary",
        "title": "A boundary comparison that excludes 18",
        "path": "rules.py",
        "base": "def can_register(age):\n    if age < 0:\n        raise ValueError(age)\n"
        "    return age >= 18\n",
        "head": "def can_register(age):\n    if age < 0:\n        raise ValueError(age)\n"
        "    return age > 18\n",
        "test": "from rules import can_register\n\n\ndef test_adult():\n"
        "    assert can_register(18)\n    assert not can_register(17)\n",
    },
    {
        "name": "missing-none-check",
        "title": "A removed None check",
        "path": "users.py",
        "base": "def display_name(user):\n    if user is None:\n        return 'guest'\n"
        "    return user['name'].title()\n",
        "head": "def display_name(user):\n    return user['name'].title()\n",
        "test": "from users import display_name\n\n\ndef test_guest():\n"
        "    assert display_name(None) == 'guest'\n\n\ndef test_name():\n"
        "    assert display_name({'name': 'ada'}) == 'Ada'\n",
    },
    {
        "name": "harmless-rename",
        "title": "A harmless change (nothing should be reported)",
        "path": "text.py",
        "base": "def initials(name):\n    parts = name.split()\n"
        "    return ''.join(p[0].upper() for p in parts)\n",
        "head": "def initials(name):\n    words = name.split()\n"
        "    return ''.join(word[0].upper() for word in words)\n",
        "test": "from text import initials\n\n\ndef test_initials():\n"
        "    assert initials('ada lovelace') == 'AL'\n",
    },
]


def review(example: dict, directory: Path, args: argparse.Namespace) -> dict:
    def git(*arguments: str) -> str:
        identity = ["-c", "user.name=demo", "-c", "user.email=demo@example.invalid",
                    "-c", "core.autocrlf=false", "-c", "commit.gpgsign=false"]  # fmt: skip
        command = ["git", "-C", str(directory), *identity, *arguments]
        return subprocess.run(command, check=True, capture_output=True, text=True).stdout.strip()

    git("init", "-q")
    test_name = f"test_{example['path']}"
    shas = []
    for version in ("base", "head"):
        for name, content in ((example["path"], example[version]), (test_name, example["test"])):
            (directory / name).write_text(content, encoding="utf-8", newline="\n")
        git("add", "-A")
        git("commit", "-q", "--allow-empty", "-m", version)
        shas.append(git("rev-parse", "HEAD"))

    output = directory / "review.json"
    command = [sys.executable, "-m", "prguard.cli", "review", "--repo", str(directory),
               "--base", shas[0], "--head", shas[1],
               "--sandbox", "--output", str(output)]  # fmt: skip
    if args.detector:
        command += ["--detector", str(args.detector)]
    if args.model:
        config = directory.parent / f"{example['name']}.yaml"
        config.write_text(f"llm_path: {json.dumps(args.model)}\n", encoding="utf-8")
        command += ["--config", str(config)]
    subprocess.run(command, check=True, capture_output=True)
    diff = difflib.unified_diff(
        example["base"].splitlines(),
        example["head"].splitlines(),
        f"a/{example['path']}",
        f"b/{example['path']}",
        lineterm="",
    )
    return {
        "name": example["name"],
        "title": example["title"],
        "diff": "\n".join(diff),
        "test": example["test"],
        "review": json.loads(output.read_text(encoding="utf-8")),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model")
    parser.add_argument("--detector", type=Path)
    args = parser.parse_args()
    records = []
    for example in EXAMPLES:
        with tempfile.TemporaryDirectory() as directory:
            records.append(review(example, Path(directory), args))
        found = records[-1]["review"]["findings"]
        print(example["name"], [f["verification_status"] for f in found], flush=True)
    content = {
        "recorded": datetime.now(UTC).date().isoformat(),
        "machine": platform.processor() or platform.machine(),
        "reviews": records,
    }
    out = ROOT / "site" / "data"
    out.mkdir(parents=True, exist_ok=True)
    (out / "reviews.json").write_text(
        json.dumps(content, indent=2) + "\n", encoding="utf-8", newline="\n"
    )


if __name__ == "__main__":
    main()
