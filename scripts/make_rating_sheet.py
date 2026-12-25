"""Make 50 blinded explanations for a person to rate from 1 to 5.

Usage: python scripts/make_rating_sheet.py --runs base-zero_val ft-q4_val
Writes data/processed/rating_sheet.csv (fill in the `rating` column) and rating_key.csv (do not
open it until you have finished). Neither is committed: they hold code from the dataset.
`--score` reads the filled sheet and writes results/explanation_ratings.json.
"""

import argparse
import csv
import json
import random
import statistics
from pathlib import Path

import pyarrow.parquet as pq

from prguard.llm.evaluate import read_reply

ROOT = Path(__file__).parents[1]
DATA = ROOT / "data" / "processed"
TOTAL = 50


def safe(cell: str) -> str:
    return "'" + cell if cell.startswith(("=", "+", "-", "@")) else cell


def make(runs: list[str], split: str) -> None:
    sheet = DATA / "rating_sheet.csv"
    if sheet.exists():
        raise SystemExit(f"{sheet} exists; it may hold your ratings, so it is not replaced")
    rows = {r["id"]: r for r in pq.read_table(DATA / f"{split}.parquet").to_pylist()}
    rng = random.Random(13)
    items = []
    for run in runs:
        lines = (ROOT / "runs" / "llm-eval" / f"{run}.jsonl").read_text(encoding="utf-8")
        found = []
        for entry in map(json.loads, lines.splitlines()):
            row = rows.get(entry["id"])
            finding = read_reply(entry["reply"], row["code"]) if row else None
            if row and row["label"] == 1 and finding and finding.has_bug:
                found.append((run, row, finding.explanation))
        items += rng.sample(found, min(TOTAL // len(runs), len(found)))
    rng.shuffle(items)
    with sheet.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["item", "buggy_code", "correct_code", "explanation", "rating_1_to_5"])
        for number, (_, row, text) in enumerate(items, 1):
            writer.writerow(
                [number, safe(row["code"]), safe(row["fixed_code"] or ""), safe(text), ""]
            )
    with (DATA / "rating_key.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["item", "run", "id"])
        writer.writerows([n, run, row["id"]] for n, (run, row, _) in enumerate(items, 1))
    print(f"{len(items)} items in {sheet}")


def score() -> None:
    with (DATA / "rating_key.csv").open(encoding="utf-8") as handle:
        key = {row["item"]: row["run"] for row in csv.DictReader(handle)}
    ratings: dict[str, list[int]] = {}
    with (DATA / "rating_sheet.csv").open(encoding="utf-8-sig") as handle:
        for row in csv.DictReader(handle):
            value = row["rating_1_to_5"].strip()
            if value:
                if value not in {"1", "2", "3", "4", "5"}:
                    raise SystemExit(f"item {row['item']}: the rating must be 1 to 5")
                ratings.setdefault(key[row["item"]], []).append(int(value))
    result = {
        run: {"rated": len(values), "mean": round(statistics.mean(values), 2)}
        for run, values in ratings.items()
    }
    path = ROOT / "results" / "explanation_ratings.json"
    path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(result, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", nargs="+")
    parser.add_argument("--split", default="val")
    parser.add_argument("--score", action="store_true")
    args = parser.parse_args()
    if args.score:
        score()
    elif args.runs:
        make(args.runs, args.split)
    else:
        parser.error("give --runs or --score")


if __name__ == "__main__":
    main()
