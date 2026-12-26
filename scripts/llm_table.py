"""Put every LLM evaluation in results/llm/ side by side.

Usage: python scripts/llm_table.py --split val
"""

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).parents[1]
COLUMNS = {
    "Usable reply": "valid_json_rate",
    "Strict JSON": "strict_json_rate",
    "JSON without fence": "unfenced_json_rate",
    "Schema without fence": "unfenced_schema_rate",
    "Precision": "precision",
    "Recall": "recall",
    "F1": "f1",
    "False alarms": "false_alarm_rate",
    "Line exact": "line_exact_over_buggy",
    "Line ±2": "line_within_2_over_buggy",
    "Fix parses": "fix_parses_rate",
}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=["val", "test", "bugsinpy"], default="val")
    args = parser.parse_args()
    runs = [
        json.loads(p.read_text(encoding="utf-8"))
        for p in sorted((ROOT / "results" / "llm").glob(f"*_{args.split}.json"))
    ]
    lines = [
        f"# LLM comparison, {args.split} split",
        "",
        "Written by `scripts/llm_table.py`.",
        "",
        "| System | Source | n | " + " | ".join(COLUMNS) + " |",
        "|---" * (3 + len(COLUMNS)) + "|",
    ]
    for source in ("mined", "synthetic", "bugsinpy", "clean"):
        for run in runs:
            m = run["metrics"].get(source)
            if not m:
                continue
            name = run["name"] + ("" if run["constrained"] else " (unconstrained)")
            cells = ["-" if m.get(k) is None else f"{m[k]:.3f}" for k in COLUMNS.values()]
            lines.append(f"| {name} | {source} | {m['n']} | " + " | ".join(cells) + " |")
    path = ROOT / "results" / f"llm_comparison_{args.split}.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
