"""List the detector's 30 worst false positives and false negatives for grouping by cause.

Usage: python scripts/error_analysis.py --run runs/focal-both
Writes data/processed/errors_<run>.csv. It holds code from the dataset, so it is not committed.
Uses validation data only.
"""

import argparse
import csv
import json
from pathlib import Path

from train_detector import ROOT

from prguard.detector.experiment import read_rows

WANTED = 30


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    args = parser.parse_args()
    threshold = json.loads((args.run / "metrics.json").read_text(encoding="utf-8"))["threshold"]
    rows = {r["id"]: r for r in read_rows(ROOT / "data" / "processed" / "val.parquet")}
    lines = (args.run / "val_scores.jsonl").read_text(encoding="utf-8").splitlines()
    scored = [(rows[e["id"]], e["score"]) for e in map(json.loads, lines)]

    false_positives = sorted(
        (p for p in scored if p[0]["label"] == 0 and p[1] >= threshold), key=lambda p: -p[1]
    )[:WANTED]
    false_negatives = sorted(
        (p for p in scored if p[0]["label"] == 1 and p[1] < threshold), key=lambda p: p[1]
    )[:WANTED]

    path = ROOT / "data" / "processed" / f"errors_{args.run.name}.csv"
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["kind", "score", "source", "bug_type", "lines", "code", "cause"])
        for kind, group in (("false_positive", false_positives),
                            ("false_negative", false_negatives)):  # fmt: skip
            for row, score in group:
                code = row["code"]
                if code.startswith(("=", "+", "-", "@")):  # stop spreadsheets running it
                    code = "'" + code
                writer.writerow(
                    [kind, f"{score:.3f}", row["source"], row["bug_type"] or "",
                     code.count("\n") + 1, code, ""]
                )  # fmt: skip
    print(f"{len(false_positives)} false positives, {len(false_negatives)} false negatives: {path}")


if __name__ == "__main__":
    main()
