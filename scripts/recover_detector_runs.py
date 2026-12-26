"""Rebuild the validation results of detector runs from a notebook's printed output.

The files of the first Kaggle session were lost, but `run_experiments.py` prints the whole
metrics file of every run. The weights cannot be recovered this way.

Usage: python scripts/recover_detector_runs.py NOTEBOOK.ipynb
Writes results/detector/NAME_val.json. Results from real run files replace them later
(`scripts/detector_table.py`).
"""

import argparse
import json
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).parents[1]


def printed_runs(text: str) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
    """The metrics of every run and the final choice, from the output of run_experiments.py."""
    decoder = json.JSONDecoder()
    runs = {}
    end = 0
    for match in re.finditer(r"^([\w-]+): training$", text, re.M):
        start = text.index("\n{", match.end()) + 1
        runs[match[1]], end = decoder.raw_decode(text, start)
    chosen, _ = decoder.raw_decode(text, text.index("\n{", end) + 1)
    return runs, chosen


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("notebook", type=Path)
    args = parser.parse_args()
    notebook = json.loads(args.notebook.read_text(encoding="utf-8"))
    (cell,) = [c for c in notebook["cells"] if "run_experiments.py" in "".join(c["source"])]
    runs, chosen = printed_runs("".join("".join(o.get("text", "")) for o in cell["outputs"]))

    out = ROOT / "results" / "detector"
    out.mkdir(parents=True, exist_ok=True)
    for name, metrics in runs.items():
        content = {
            "run": name,
            "final": name in chosen["seed_runs"],
            "recovered_from": "printed output of the first Kaggle session",
            **metrics,
        }
        (out / f"{name}_val.json").write_text(
            json.dumps(content, indent=2) + "\n", encoding="utf-8", newline="\n"
        )
        print(name)


if __name__ == "__main__":
    main()
