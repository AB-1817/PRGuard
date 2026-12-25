"""Write the fine-tuning files from the Phase 2 splits. Same splits, no new ones.

Usage: python scripts/build_llm_data.py [--data DIR]
Writes llm_train.jsonl and llm_val.jsonl next to the parquet files, and
results/llm_data_report.json.
"""

import argparse
import json
from collections import Counter
from pathlib import Path

import pyarrow.parquet as pq
import yaml

from prguard.llm.training_data import balance, example

ROOT = Path(__file__).parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=ROOT / "data" / "processed")
    args = parser.parse_args()
    config = yaml.safe_load((ROOT / "configs" / "llm.yaml").read_text(encoding="utf-8"))

    report: dict = {}
    for split in ("train", "val"):
        rows = pq.read_table(args.data / f"{split}.parquet").to_pylist()
        chosen = balance(rows, config["clean_share"], config["seed"])
        with (args.data / f"llm_{split}.jsonl").open("w", encoding="utf-8", newline="\n") as out:
            for row in chosen:
                item = example(row, config["seed"], config["steering_share"])
                out.write(json.dumps(item, ensure_ascii=False) + "\n")
        report[split] = {
            "examples": len(chosen),
            "clean_share": round(sum(r["label"] == 0 for r in chosen) / len(chosen), 4),
            "by_source": Counter(r["source"] for r in chosen),
        }
    path = ROOT / "results" / "llm_data_report.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
