"""Compare function lengths in the training data and BugsInPy. Reads test data, so it logs."""

import json
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
import yaml
from transformers import AutoTokenizer

ROOT = Path(__file__).parents[1]


def main() -> None:
    config = yaml.safe_load((ROOT / "configs" / "detector.yaml").read_text())
    tokenizer = AutoTokenizer.from_pretrained(config["model"], revision=config["revision"])
    with (ROOT / "results" / "test_access.log").open("a", encoding="utf-8") as log:
        log.write(f"{datetime.now(UTC).isoformat(timespec='seconds')} length statistics only\n")
    output = {}
    for name in ("train", "bugsinpy"):
        rows = pq.read_table(ROOT / "data" / "processed" / f"{name}.parquet").to_pylist()
        lines = np.array([r["code"].count("\n") + 1 for r in rows])
        tokens = np.array(
            [len(tokenizer.encode(r["code"], add_special_tokens=False)) for r in rows]
        )
        output[name] = {
            "samples": len(rows),
            "median_lines": float(np.median(lines)),
            "max_lines": int(lines.max()),
            "median_tokens": float(np.median(tokens)),
            "share_over_limit": round(float((tokens > config["max_length"] - 4).mean()), 4),
        }
    path = ROOT / "results" / "length_gap.json"
    path.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
