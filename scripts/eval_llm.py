"""Evaluate a GGUF model on a fixed sample. Every system must be run on the same sample.

Usage:
  python scripts/eval_llm.py --name base-zero --split val
  python scripts/eval_llm.py --name base-few --split val --few-shot
  python scripts/eval_llm.py --name ft-q4 --split val --model runs/llm/model-q4_k_m.gguf
Add --unconstrained to measure how often the model writes valid JSON on its own.
Add --rescore to recompute the metrics of a finished run from its cached replies, without the
model.
Replies are cached in runs/llm-eval/, so an interrupted run continues. The test split is logged.
"""

import argparse
import json
import platform
import random
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq

from prguard.config import RuntimeConfig
from prguard.llm.evaluate import by_source
from prguard.llm.inference import LlamaCppLLM, PromptTooLong
from prguard.llm.prompts import build_messages, fixed_marker
from prguard.llm.training_data import example

ROOT = Path(__file__).parents[1]
SEED = 13
PER_GROUP = 50  # buggy and clean functions drawn from each source


def sample(rows: list[dict[str, Any]], per_group: int, seed: int) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    chosen = []
    for source in ("mined", "synthetic", "bugsinpy", "clean"):
        for label in (1, 0):
            group = sorted(
                (r for r in rows if r["source"] == source and r["label"] == label),
                key=lambda r: r["id"],
            )
            chosen += rng.sample(group, min(per_group, len(group)))
    return chosen


def shots(data: Path) -> list[dict[str, str]]:
    """Three short training examples as earlier turns of the conversation."""
    rows = pq.read_table(data / "train.parquet").to_pylist()
    rng = random.Random(SEED)
    turns: list[dict[str, str]] = []
    for source, label in (("synthetic", 1), ("clean", 0), ("mined", 1)):
        short = sorted(
            (
                r
                for r in rows
                if r["source"] == source and r["label"] == label and r["code"].count("\n") < 10
            ),
            key=lambda r: r["id"],
        )
        item = example(rng.choice(short), SEED)
        turns += [item["messages"][1], {"role": "assistant", "content": item["target"]}]
    return turns


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", required=True)
    parser.add_argument("--split", choices=["val", "test", "bugsinpy"], default="val")
    parser.add_argument("--model", help="a local GGUF file; default: the stock model")
    parser.add_argument("--few-shot", action="store_true")
    parser.add_argument("--unconstrained", action="store_true")
    parser.add_argument("--rescore", action="store_true")
    parser.add_argument("--per-group", type=int, default=PER_GROUP)
    parser.add_argument("--data", type=Path, default=ROOT / "data" / "processed")
    args = parser.parse_args()

    if args.split == "test":
        with (ROOT / "results" / "test_access.log").open("a", encoding="utf-8") as log:
            now = datetime.now(UTC).isoformat(timespec="seconds")
            log.write(f"{now} LLM evaluation {args.name}\n")
    rows = sample(
        pq.read_table(args.data / f"{args.split}.parquet").to_pylist(), args.per_group, SEED
    )

    out = ROOT / "results" / "llm"
    path = out / f"{args.name}_{args.split}.json"
    cache = ROOT / "runs" / "llm-eval" / f"{args.name}_{args.split}.jsonl"
    cache.parent.mkdir(parents=True, exist_ok=True)
    done: dict[str, dict[str, Any]] = {}
    if cache.exists():
        for line in cache.read_text(encoding="utf-8").splitlines():
            entry = json.loads(line)
            done[entry["id"]] = entry
    if args.rescore:
        result = json.loads(path.read_text(encoding="utf-8"))
        result["metrics"] = by_source(rows, [done[row["id"]]["reply"] for row in rows])
        path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
        return

    config = RuntimeConfig(llm_path=args.model, max_output_tokens=768)
    llm = LlamaCppLLM(config, constrained=not args.unconstrained)
    examples = shots(args.data) if args.few_shot else []
    with cache.open("a", encoding="utf-8", newline="\n") as handle:
        for number, row in enumerate(rows, 1):
            if row["id"] in done:
                continue
            messages = build_messages(row["code"], marker=fixed_marker(f"{SEED}:{row['id']}"))
            started = time.perf_counter()
            try:
                completion = llm.complete([messages[0], *examples, messages[1]])
                reply, tokens = completion.text, completion.completion_tokens
            except PromptTooLong:
                reply, tokens = "", 0
            entry = {
                "id": row["id"],
                "reply": reply,
                "seconds": round(time.perf_counter() - started, 2),
                "tokens": tokens,
            }
            done[row["id"]] = entry
            handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
            handle.flush()
            print(f"{number}/{len(rows)}", flush=True)

    used = [done[row["id"]] for row in rows]
    result = {
        "name": args.name,
        "split": args.split,
        "model": llm.version,
        "few_shot": args.few_shot,
        "constrained": not args.unconstrained,
        "samples": len(rows),
        "median_seconds": sorted(e["seconds"] for e in used)[len(used) // 2],
        "cpu": platform.processor() or platform.machine(),
        "metrics": by_source(rows, [e["reply"] for e in used]),
    }
    out.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
