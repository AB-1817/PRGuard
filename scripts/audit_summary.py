"""Summarise the label audit into results/label_audit.json.

Usage: uv run python scripts/audit_summary.py
Reads the owner's labelled sheet and the separate AI screen, both kept locally in data/processed.
"""

import csv
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).parents[1]
DATA = ROOT / "data" / "processed"


def read(name: str) -> list[dict]:
    csv.field_size_limit(10**7)  # whole functions are stored in one cell
    with (DATA / name).open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def main() -> None:
    owner = read("audit_100_labeled.csv")
    screen = read("audit_100_model.csv")
    if [row["pair"] for row in owner] != [row["pair"] for row in screen]:
        raise SystemExit("The two sheets do not list the same samples in the same order.")
    labels = [row["is_real_bug_fix(y/n)"].strip().lower() for row in owner]
    if set(labels) - {"y", "n"}:
        raise SystemExit("Every row of the owner's sheet needs y or n.")
    verdicts = [row["model_verdict"] for row in screen]
    pairs = Counter(zip(verdicts, labels, strict=True))
    output = {
        "sample": "mined training pairs, random",
        "size": len(owner),
        "owner_audit": {"real_fix": labels.count("y"), "not_a_fix": labels.count("n")},
        "ai_screen": {
            "real_fix": verdicts.count("y"),
            "not_a_fix": verdicts.count("n"),
            "unsure": verdicts.count("unsure"),
        },
        "ai_then_owner": {f"{a}/{b}": count for (a, b), count in sorted(pairs.items())},
    }
    path = ROOT / "results" / "label_audit.json"
    path.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
