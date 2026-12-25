"""Freeze the benchmark cases from the test split.

Usage: python scripts/build_benchmark.py
Writes data/benchmark/cases.jsonl (dataset code, not committed) and
results/benchmark_manifest.json with its hash, so a later change to the cases shows.
"""

import hashlib
import json
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

import pyarrow.parquet as pq
import yaml

from prguard.benchmark.cases import build_cases

ROOT = Path(__file__).parents[1]


def main() -> None:
    config = yaml.safe_load((ROOT / "configs" / "benchmark.yaml").read_text(encoding="utf-8"))
    out = ROOT / "data" / "benchmark" / "cases.jsonl"
    if out.exists():
        raise SystemExit(f"{out} is frozen. Delete it only if no system has been run on it.")
    with (ROOT / "results" / "test_access.log").open("a", encoding="utf-8") as log:
        now = datetime.now(UTC).isoformat(timespec="seconds")
        log.write(f"{now} benchmark construction (no system evaluated)\n")
    rows = pq.read_table(ROOT / "data" / "processed" / "test.parquet").to_pylist()
    cases = build_cases(
        rows, config["cases_per_kind"], tuple(config["extra_functions"]), config["seed"]
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    text = "".join(json.dumps(case, ensure_ascii=False) + "\n" for case in cases)
    out.write_text(text, encoding="utf-8", newline="\n")
    manifest = {
        "config": config,
        "cases": len(cases),
        "by_kind": Counter(c["kind"] for c in cases),
        "changed_functions": sum(len(c["files"]) for c in cases),
        "repositories": len({c["repo_group"] for c in cases}),
        "sha256": hashlib.sha256(text.encode()).hexdigest(),
        "bugsinpy_cases": 0,
        "note": "No BugsInPy reproductions yet, and no case has tests to run.",
    }
    path = ROOT / "results" / "benchmark_manifest.json"
    path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
