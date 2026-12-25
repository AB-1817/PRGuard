"""Train the detector once and score the validation split.

Usage:
  python scripts/train_detector.py --name smoke --smoke 200
  python scripts/train_detector.py --name focal --set loss=focal --resume
"""

import argparse
import json
from pathlib import Path
from typing import Any

import torch
import yaml
from transformers import AutoTokenizer

from prguard.detector.experiment import DetectorConfig, EvalConfig, read_rows, run
from prguard.detector.model import load_detector, unixcoder_affixes

ROOT = Path(__file__).parents[1]


def load_settings(path: Path, overrides: list[str]) -> DetectorConfig:
    values: dict[str, Any] = yaml.safe_load(path.read_text(encoding="utf-8"))
    for item in overrides:
        key, _, value = item.partition("=")
        if key not in values:
            raise SystemExit(f"unknown setting: {key}")
        values[key] = yaml.safe_load(value)
    return DetectorConfig.model_validate(values)


def build(config: DetectorConfig, seed: int) -> tuple[torch.nn.Module, Any]:
    tokenizer = AutoTokenizer.from_pretrained(config.model, revision=config.revision)
    torch.manual_seed(seed)  # before loading, so the new output layer is reproducible
    model = load_detector(config.model, config.revision, config.dropout)
    return model.to("cuda" if torch.cuda.is_available() else "cpu"), tokenizer


def main(argv: list[str] | None = None) -> dict[str, Any]:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", required=True)
    parser.add_argument("--config", type=Path, default=ROOT / "configs" / "detector.yaml")
    parser.add_argument("--set", action="append", default=[], metavar="KEY=VALUE")
    parser.add_argument("--seed", type=int, help="default: the first seed in the config")
    parser.add_argument("--data", type=Path, default=ROOT / "data" / "processed")
    parser.add_argument("--out", type=Path, default=ROOT / "runs")
    parser.add_argument("--smoke", type=int, help="train on N samples for one epoch")
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args(argv)

    config = load_settings(args.config, args.set)
    settings = EvalConfig.model_validate(
        yaml.safe_load((ROOT / "configs" / "eval.yaml").read_text(encoding="utf-8"))
    )
    seed = config.seeds[0] if args.seed is None else args.seed
    model, tokenizer = build(config, seed)
    prefix, suffix = unixcoder_affixes(tokenizer)

    def tokenize(text: str) -> list[int]:
        return list(tokenizer.encode(text, add_special_tokens=False))

    metrics = run(
        model,
        tokenize,
        prefix,
        suffix,
        tokenizer.pad_token_id,
        config,
        settings,
        seed,
        read_rows(args.data / "train.parquet"),
        read_rows(args.data / "val.parquet"),
        args.out / args.name,
        smoke=args.smoke,
        resume=args.resume,
    )
    print(json.dumps(metrics, indent=2))
    return metrics


if __name__ == "__main__":
    main()
