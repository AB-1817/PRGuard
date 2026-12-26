"""Where the detector goes wrong: catch rate per bug type, and its 30 worst mistakes of each kind.

Usage: python scripts/error_analysis.py --run runs/focal-both
Writes results/detector_errors.json, and data/processed/errors_<run>.csv with the 60 mistakes. The
CSV holds code from the dataset, so it is not committed.
Uses validation data only.
"""

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

from train_detector import ROOT

from prguard.detector.experiment import read_rows

WANTED = 30

# Causes for the shipped run, by position in the list: one pass by an AI reader, not a human audit.
READ_RUN = "bce-both-window"
CAUSES = {
    "false_positive": {
        "uses_names_of_an_enclosing_function": {3, 8, 11, 13, 14, 23, 30},
        "code_looks_wrong_or_unfinished": {1, 2, 17, 27},
    },
    "false_negative": {
        "something_is_missing": {1, 6, 9, 10, 14, 15, 18, 22, 23, 28, 29},
        "visible_mistake": {13, 20, 25, 30},
        "not_a_bug": {16, 19},
    },
}
OTHERWISE = {
    "false_positive": "no_visible_reason",
    "false_negative": "needs_project_knowledge",
}


def causes(kind: str) -> dict[str, int]:
    named = {n: name for name, places in CAUSES[kind].items() for n in places}
    return dict(Counter(named.get(n, OTHERWISE[kind]) for n in range(1, WANTED + 1)))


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

    flagged: dict[str, list[bool]] = defaultdict(list)
    for row, score in scored:
        name = f"{row['source']}/{'buggy' if row['label'] else 'clean'}"
        flagged[name].append(score >= threshold)
        if row["source"] == "synthetic" and row["label"]:
            flagged[f"{name}/{row['bug_type']}"].append(score >= threshold)
    output: dict = {
        "run": args.run.name,
        "split": "val",
        "threshold": threshold,
        "flagged": {
            name: {"n": len(hits), "share": round(sum(hits) / len(hits), 3)}
            for name, hits in sorted(flagged.items())
        },
    }
    if args.run.name == READ_RUN:
        output["causes_read_by"] = "AI reader, one pass, not a human audit"
        output["causes_of_worst_30"] = {kind: causes(kind) for kind in CAUSES}
    results = ROOT / "results" / "detector_errors.json"
    results.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(output, indent=2))
    print(f"{len(false_positives)} false positives, {len(false_negatives)} false negatives: {path}")


if __name__ == "__main__":
    main()
