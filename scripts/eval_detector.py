"""Score a trained detector on one split, using the threshold chosen on validation data.

Usage:
  python scripts/eval_detector.py --run runs/focal-both --split bugsinpy
Reading the test split is logged in results/test_access.log. Do it only for the final runs.
"""

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path

import torch
import yaml
from train_detector import ROOT, build

from prguard.detector.data import encode_rows
from prguard.detector.experiment import (
    DetectorConfig,
    EvalConfig,
    evaluate,
    predict,
    read_rows,
)
from prguard.detector.model import unixcoder_affixes


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--split", choices=["val", "test", "bugsinpy"], required=True)
    parser.add_argument("--data", type=Path, default=ROOT / "data" / "processed")
    args = parser.parse_args()

    saved = json.loads((args.run / "config.json").read_text(encoding="utf-8"))
    seed, smoke = saved.pop("seed"), saved.pop("smoke")
    if smoke:
        raise SystemExit("this is a smoke run; its scores mean nothing")
    config = DetectorConfig.model_validate(saved)
    settings = EvalConfig.model_validate(
        yaml.safe_load((ROOT / "configs" / "eval.yaml").read_text(encoding="utf-8"))
    )
    threshold = json.loads((args.run / "metrics.json").read_text(encoding="utf-8"))["threshold"]

    if args.split == "test":
        with (ROOT / "results" / "test_access.log").open("a", encoding="utf-8") as log:
            now = datetime.now(UTC).isoformat(timespec="seconds")
            log.write(f"{now} detector evaluation of {args.run.name}\n")
    rows = read_rows(args.data / f"{args.split}.parquet")

    model, tokenizer = build(config, seed)
    weights = torch.load(args.run / "best.pt", map_location="cpu", weights_only=True)
    model.load_state_dict(weights["model"])
    prefix, suffix = unixcoder_affixes(tokenizer)

    def tokenize(text: str) -> list[int]:
        return list(tokenizer.encode(text, add_special_tokens=False))

    examples, cut = encode_rows(
        rows, tokenize, prefix, suffix, config.max_length, config.truncation
    )
    scores = predict(model, examples, config.batch_size, tokenizer.pad_token_id)

    out = ROOT / "results" / "detector"
    out.mkdir(parents=True, exist_ok=True)
    with (args.run / f"{args.split}_scores.jsonl").open("w", encoding="utf-8") as handle:
        for row, score in zip(rows, scores, strict=True):
            handle.write(json.dumps({"id": row["id"], "score": score}) + "\n")
    result = {
        "run": args.run.name,
        "split": args.split,
        "seed": seed,
        "threshold": threshold,
        "samples": len(rows),
        "truncated": cut,
        "config": config.model_dump(),
        "metrics": evaluate(rows, scores, threshold, settings),
    }
    chosen = args.run.parent / "chosen.json"
    if chosen.exists():
        seeds = json.loads(chosen.read_text(encoding="utf-8"))["seed_runs"]
        result["final"] = args.run.name in seeds
    path = out / f"{args.run.name}_{args.split}.json"
    path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(result["metrics"], indent=2))


if __name__ == "__main__":
    main()
