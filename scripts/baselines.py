"""Fit and score the baselines.

Usage:
  uv run --extra data python scripts/baselines.py                 # validation split
  uv run --extra data --extra llm python scripts/baselines.py --llm --limit 200
The test split is only read with `--split test`, and each such read is logged.
"""

import argparse
import json
import random
from datetime import UTC, datetime
from pathlib import Path

import pyarrow.parquet as pq
import yaml
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

from prguard.detector.metrics import Row, best_threshold, report

ROOT = Path(__file__).parents[1]
DATA = ROOT / "data" / "processed"
RESULTS = ROOT / "results"


def load(split: str, reason: str) -> list[dict]:
    if split == "test":
        with (RESULTS / "test_access.log").open("a", encoding="utf-8") as log:
            log.write(f"{datetime.now(UTC).isoformat(timespec='seconds')} {reason}\n")
    name = "bugsinpy" if split == "bugsinpy" else split
    return list(pq.read_table(DATA / f"{name}.parquet").to_pylist())


def to_rows(samples: list[dict], scores: list[float]) -> list[Row]:
    return [
        Row(s["label"], float(x), s["source"], s["pair_id"], s.get("realistic", False))
        for s, x in zip(samples, scores, strict=True)
    ]


def llm_scores(samples: list[dict], cache: Path) -> list[float]:
    """1 if the stock model reports a bug. Resumable, one JSON line per sample."""
    from pydantic import ValidationError

    from prguard.config import RuntimeConfig
    from prguard.llm.inference import LlamaCppLLM, PromptTooLong
    from prguard.llm.prompts import build_messages, fixed_marker, parse_finding

    done: dict[str, float] = {}
    if cache.exists():
        for line in cache.read_text(encoding="utf-8").splitlines():
            entry = json.loads(line)
            done[entry["id"]] = entry["score"]
    llm = LlamaCppLLM(RuntimeConfig(max_output_tokens=768))
    with cache.open("a", encoding="utf-8") as handle:
        for number, sample in enumerate(samples, 1):
            if sample["id"] in done:
                continue
            try:
                marker = fixed_marker(f"13:{sample['id']}")
                reply = llm.complete(build_messages(sample["code"], marker=marker)).text
                score = float(parse_finding(reply, sample["code"]).has_bug)
            except (PromptTooLong, ValidationError):
                score = 0.0  # no usable answer counts as "no bug"
            done[sample["id"]] = score
            handle.write(json.dumps({"id": sample["id"], "score": score}) + "\n")
            handle.flush()
            print(f"{number}/{len(samples)}", end="\r")
    return [done[s["id"]] for s in samples]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", choices=["val", "test", "bugsinpy"], default="val")
    parser.add_argument("--llm", action="store_true", help="also run the stock LLM (slow on CPU)")
    parser.add_argument("--limit", type=int, help="random subset for the LLM baseline")
    args = parser.parse_args()
    config = yaml.safe_load((ROOT / "configs" / "eval.yaml").read_text())
    RESULTS.mkdir(exist_ok=True)

    train = load("train", "baseline fit")
    val = load("val", "threshold selection")
    target = val if args.split == "val" else load(args.split, "baseline evaluation")
    prior = sum(s["label"] for s in train) / len(train)

    vectorizer = TfidfVectorizer(
        token_pattern=r"\w+|[^\w\s]+", ngram_range=(1, 2), min_df=2, max_features=200_000
    )
    model = LogisticRegression(max_iter=2000, class_weight="balanced")
    model.fit(vectorizer.fit_transform([s["code"] for s in train]), [s["label"] for s in train])

    def tfidf(samples: list[dict]) -> list[float]:
        return list(model.predict_proba(vectorizer.transform([s["code"] for s in samples]))[:, 1])

    def constant(samples: list[dict]) -> list[float]:
        rng = random.Random(config["seed"])
        return [prior if rng.random() < 0.5 else prior + 1e-9 for _ in samples]  # random ranking

    output: dict = {"split": args.split, "train_prior": prior, "systems": {}}
    realistic_val = [s for s in val if s["realistic"]]
    for name, scorer in {"random_at_prior": constant, "tfidf_logreg": tfidf}.items():
        threshold = best_threshold([s["label"] for s in realistic_val], scorer(realistic_val))
        output["systems"][name] = {
            "threshold": threshold,
            "metrics": report(
                to_rows(target, scorer(target)),
                threshold,
                config["fixed_precision"],
                config["calibration_bins"],
            ),
        }
    if args.llm:
        subset = target
        if args.limit and args.limit < len(target):
            subset = random.Random(config["seed"]).sample(target, args.limit)
        scores = llm_scores(subset, RESULTS / f"llm_zeroshot_{args.split}.jsonl")
        output["systems"]["stock_llm_zeroshot"] = {
            "threshold": 0.5,
            "evaluated_on": len(subset),
            "note": "yes/no answers, so ranking metrics are coarse; not the same rows if limited",
            "metrics": report(
                to_rows(subset, scores),
                0.5,
                config["fixed_precision"],
                config["calibration_bins"],
            ),
        }

    path = RESULTS / f"baselines_{args.split}.json"
    path.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(table(output))


def table(output: dict) -> str:
    lines = [
        f"Split: {output['split']}",
        "",
        "| System | Subset | n | Prevalence | PR-AUC | ROC-AUC | F1 | Pair accuracy |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for name, system in output["systems"].items():
        for subset, m in system["metrics"].items():
            values = [
                f"{m[k]:.3f}" if m.get(k) is not None else "-"
                for k in ("pr_auc", "roc_auc", "f1", "pair_accuracy")
            ]
            lines.append(
                f"| {name} | {subset} | {m['n']} | {m['prevalence']:.3f} | {' | '.join(values)} |"
            )
    return "\n".join(lines)


if __name__ == "__main__":
    main()
