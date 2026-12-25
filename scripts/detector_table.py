"""Write the table comparing the detector with the baselines, from the files in results/.

Usage: python scripts/detector_table.py --split val
"""

import argparse
import json
import statistics
from pathlib import Path
from typing import Any

ROOT = Path(__file__).parents[1]
RESULTS = ROOT / "results"
METRICS = ("pr_auc", "roc_auc", "f1", "recall_at_precision_0.5", "calibration_error",
           "pair_accuracy")  # fmt: skip
HEADINGS = ("PR-AUC", "ROC-AUC", "F1", "Recall at precision 0.5", "Calibration error",
            "Pair accuracy")  # fmt: skip


def cell(values: list[float]) -> str:
    if not values:
        return "-"
    if len(values) == 1:
        return f"{values[0]:.3f}"
    return f"{statistics.mean(values):.3f} ± {statistics.stdev(values):.3f}"


def collect(runs: Path) -> None:
    """Copy the validation metrics of finished training runs into results/detector/."""
    chosen_file = runs / "chosen.json"
    chosen = json.loads(chosen_file.read_text(encoding="utf-8")) if chosen_file.exists() else {}
    out = RESULTS / "detector"
    out.mkdir(parents=True, exist_ok=True)
    for path in sorted(runs.glob("*/metrics.json")):
        metrics = json.loads(path.read_text(encoding="utf-8"))
        if metrics.get("smoke"):
            continue
        name = path.parent.name
        content = {"run": name, "final": name in chosen.get("seed_runs", []), **metrics}
        (out / f"{name}_val.json").write_text(
            json.dumps(content, indent=2) + "\n", encoding="utf-8", newline="\n"
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=["val", "test", "bugsinpy"], default="val")
    args = parser.parse_args()
    if args.split == "val" and (ROOT / "runs").is_dir():
        collect(ROOT / "runs")

    systems: dict[str, list[dict[str, Any]]] = {}
    baselines = RESULTS / f"baselines_{args.split}.json"
    if baselines.exists():
        for name, system in json.loads(baselines.read_text(encoding="utf-8"))["systems"].items():
            systems[name] = [system["metrics"]]
    for path in sorted((RESULTS / "detector").glob(f"*_{args.split}.json")):
        result = json.loads(path.read_text(encoding="utf-8"))
        name = result["run"]
        if "-seed" in name or result.get("final"):
            name = "detector (final, over seeds)"
        systems.setdefault(name, []).append(result["metrics"])

    lines = [
        f"# Detector comparison, {args.split} split",
        "",
        "Written by `scripts/detector_table.py`. Where several seeds exist: mean ± standard "
        "deviation.",
        "",
        "| System | Subset | n | Prevalence | " + " | ".join(HEADINGS) + " |",
        "|---" * (4 + len(HEADINGS)) + "|",
    ]
    subsets = list(dict.fromkeys(s for runs in systems.values() for run in runs for s in run))
    for subset in subsets:
        for name, runs in systems.items():
            present = [run[subset] for run in runs if subset in run]
            if not present:
                continue
            cells = [cell([m[key] for m in present if m.get(key) is not None]) for key in METRICS]
            first = present[0]
            lines.append(
                f"| {name} | {subset} | {first['n']} | {first['prevalence']:.3f} | "
                + " | ".join(cells)
                + " |"
            )
    out = RESULTS / f"detector_comparison_{args.split}.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
