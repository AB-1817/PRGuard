"""Count how many functions are longer than the detector's input. Train and val only."""

import json
from pathlib import Path

import pyarrow.parquet as pq
import yaml
from transformers import AutoTokenizer

from prguard.detector.encoding import encode
from prguard.detector.model import unixcoder_affixes

ROOT = Path(__file__).parents[1]


def main() -> None:
    config = yaml.safe_load((ROOT / "configs" / "detector.yaml").read_text())
    tokenizer = AutoTokenizer.from_pretrained(config["model"], revision=config["revision"])
    prefix, suffix = unixcoder_affixes(tokenizer)

    def tokenize(text: str) -> list[int]:
        return list(tokenizer.encode(text, add_special_tokens=False))

    output: dict = {"max_length": config["max_length"], "splits": {}}
    for split in ("train", "val"):
        rows = pq.read_table(ROOT / "data" / "processed" / f"{split}.parquet").to_pylist()
        cut = [
            r for r in rows if encode(r["code"], tokenize, prefix, suffix, config["max_length"])[1]
        ]
        output["splits"][split] = {
            "samples": len(rows),
            "truncated": len(cut),
            "truncated_share": round(len(cut) / len(rows), 4),
            "truncated_buggy": sum(r["label"] for r in cut),
        }
    path = ROOT / "results" / "token_lengths.json"
    path.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
