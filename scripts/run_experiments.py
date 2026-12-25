"""Run every detector experiment in order. Safe to start again after an interruption.

The loss, the training sources and the truncation are each chosen by PR-AUC on the real
(mined) validation pairs. Test data is not read.

Usage: python scripts/run_experiments.py [--data DIR] [--out DIR]
"""

import argparse
import json
from pathlib import Path
from typing import Any

from train_detector import ROOT, load_settings
from train_detector import main as train_one

CONFIG = ROOT / "configs" / "detector.yaml"


def score(metrics: dict[str, Any]) -> float:
    return float(metrics["metrics"]["mined"]["pr_auc"])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=ROOT / "data" / "processed")
    parser.add_argument("--out", type=Path, default=ROOT / "runs")
    args = parser.parse_args()
    first, *other_seeds = load_settings(CONFIG, []).seeds

    def one(name: str, settings: list[str], seed: int) -> dict[str, Any]:
        done = args.out / name / "metrics.json"
        if done.exists():
            print(f"{name}: already finished")
            return dict(json.loads(done.read_text(encoding="utf-8")))
        print(f"{name}: training")
        command = ["--name", name, "--seed", str(seed), "--data", str(args.data)]
        command += ["--out", str(args.out), "--resume"]
        for item in settings:
            command += ["--set", item]
        result = train_one(command)
        # Only the best weights of finished runs are needed; the resume file is large.
        (args.out / name / "last.pt").unlink(missing_ok=True)
        return result

    def best_of(options: dict[str, tuple[str, list[str]]]) -> str:
        results = {label: score(one(name, s, first)) for label, (name, s) in options.items()}
        return max(results, key=lambda label: results[label])

    loss = best_of({loss: (f"{loss}-both", [f"loss={loss}"]) for loss in ("bce", "focal")})
    both = "[mined, synthetic, clean]"
    source_runs = {both: (f"{loss}-both", [f"loss={loss}"])}
    for label, listed in (("mined", "[mined, clean]"), ("synthetic", "[synthetic, clean]")):
        source_runs[listed] = (f"{loss}-{label}", [f"loss={loss}", f"sources={listed}"])
    sources = best_of(source_runs)

    base = [f"loss={loss}", f"sources={sources}"]
    head_run = source_runs[sources][0]
    truncation = best_of(
        {
            "head": (head_run, base),
            "window": (f"{head_run}-window", [*base, "truncation=window"]),
        }
    )
    final = head_run if truncation == "head" else f"{head_run}-window"
    for seed in other_seeds:
        one(f"final-seed{seed}", [*base, f"truncation={truncation}"], seed)

    chosen = {
        "final_run": final,
        "seed_runs": [final, *(f"final-seed{seed}" for seed in other_seeds)],
        "loss": loss,
        "sources": sources,
        "truncation": truncation,
    }
    (args.out / "chosen.json").write_text(json.dumps(chosen, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(chosen, indent=2))


if __name__ == "__main__":
    main()
