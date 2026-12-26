"""On which real bugs does the detector score the buggy version above its fix?

Splits the mined validation pairs with the rule in `prguard.data.fix_kind`. Chance is 0.5. The
intervals are 95% bootstrap intervals over repository groups. Test data is not read.

Usage: python scripts/pair_accuracy_by_kind.py
Needs the finished runs in runs/. Writes results/pair_accuracy_by_kind.json.
"""

import json
import random
from collections import defaultdict
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq

from prguard.data.fix_kind import fix_kind

ROOT = Path(__file__).parents[1]
SEED = 2026
RESAMPLES = 2000


def pair_points(buggy: float, fixed: float) -> float:
    """1 if the buggy version scores higher, 0.5 for a tie."""
    return 1.0 if buggy > fixed else 0.5 if buggy == fixed else 0.0


def interval(groups: list[list[float]], rng: random.Random) -> list[float]:
    """Resample whole repository groups, because functions of one project are alike."""
    means = []
    for _ in range(RESAMPLES):
        drawn = [value for group in rng.choices(groups, k=len(groups)) for value in group]
        means.append(sum(drawn) / len(drawn))
    means.sort()
    return [round(means[int(q * RESAMPLES)], 3) for q in (0.025, 0.975)]


def main() -> None:
    runs = json.loads((ROOT / "runs" / "chosen.json").read_text(encoding="utf-8"))["seed_runs"]
    scores = []
    for run in runs:
        lines = (ROOT / "runs" / run / "val_scores.jsonl").read_text(encoding="utf-8").splitlines()
        scores.append({row["id"]: row["score"] for row in map(json.loads, lines)})

    pairs: dict[str, dict[int, dict[str, Any]]] = defaultdict(dict)
    for row in pq.read_table(ROOT / "data" / "processed" / "val.parquet").to_pylist():
        if row["source"] in ("mined", "synthetic") and row["pair_id"]:
            pairs[row["pair_id"]][row["label"]] = row

    # subset -> one (repository group, points per seed) for each pair
    subsets: dict[str, list[tuple[str, list[float]]]] = defaultdict(list)
    for pair in pairs.values():
        if len(pair) != 2:
            continue
        buggy, fixed = pair[1], pair[0]
        points = [pair_points(s[buggy["id"]], s[fixed["id"]]) for s in scores]
        names = [buggy["source"]]
        if buggy["source"] == "mined":
            names.append(f"mined/{fix_kind(buggy['code'], buggy['fixed_code'])}")
        for name in names:
            subsets[name].append((buggy["repo_group"], points))

    output: dict[str, Any] = {"runs": runs, "chance": 0.5, "subsets": {}}
    for name, items in sorted(subsets.items()):
        groups: dict[str, list[float]] = defaultdict(list)
        for group, points in items:
            groups[group].append(sum(points) / len(points))
        per_seed = [sum(p[i] for _, p in items) / len(items) for i in range(len(runs))]
        output["subsets"][name] = {
            "pairs": len(items),
            "repo_groups": len(groups),
            "pair_accuracy": round(sum(per_seed) / len(per_seed), 3),
            "per_seed": [round(value, 3) for value in per_seed],
            "interval_95": interval(list(groups.values()), random.Random(SEED)),
        }
    path = ROOT / "results" / "pair_accuracy_by_kind.json"
    path.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
