"""One detector run: prepare data, train, score validation data, write the results."""

import json
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any, Literal, cast

import pyarrow.parquet as pq
import torch
from pydantic import BaseModel, ConfigDict

from prguard.detector.data import Row, encode_rows, select_sources, smoke_subset
from prguard.detector.encoding import Tokenize
from prguard.detector.losses import make_loss
from prguard.detector.metrics import Row as MetricRow
from prguard.detector.metrics import best_threshold, report
from prguard.detector.train import FunctionDataset, TrainConfig, collate, train


class DetectorConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    model: str
    revision: str
    max_length: int
    truncation: Literal["head", "window"]
    dropout: float
    loss: Literal["bce", "focal"]
    focal_gamma: float
    sources: list[str]
    epochs: int
    batch_size: int
    accumulation_steps: int
    learning_rate: float
    weight_decay: float
    warmup_fraction: float
    max_grad_norm: float
    patience: int
    seeds: list[int]
    amp: bool


class EvalConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fixed_precision: float
    calibration_bins: int
    seed: int


def read_rows(path: Path) -> list[Row]:
    return list(pq.read_table(path).to_pylist())


def predict(
    model: torch.nn.Module,
    examples: Sequence[dict[str, object]],
    batch_size: int,
    pad_id: int,
) -> list[float]:
    """Bug scores in [0, 1], in the order of the examples."""
    device = next(model.parameters()).device
    model.eval()
    # Batches of similar length need little padding, which saves most of the time on a CPU.
    order = sorted(
        range(len(examples)), key=lambda i: len(cast(list[int], examples[i]["input_ids"]))
    )
    scores = [0.0] * len(examples)
    with torch.no_grad():
        for start in range(0, len(order), batch_size):
            chosen = order[start : start + batch_size]
            batch = collate([examples[i] for i in chosen], pad_id)
            logits = model(batch["input_ids"].to(device), batch["attention_mask"].to(device))
            for i, score in zip(chosen, torch.sigmoid(logits.float()).tolist(), strict=True):
                scores[i] = score
    return scores


def metric_rows(rows: Sequence[Row], scores: Sequence[float]) -> list[MetricRow]:
    return [
        MetricRow(r["label"], s, r["source"], r["pair_id"], r.get("realistic", False))
        for r, s in zip(rows, scores, strict=True)
    ]


def evaluate(
    rows: Sequence[Row], scores: Sequence[float], threshold: float, settings: EvalConfig
) -> dict[str, Any]:
    return report(
        metric_rows(rows, scores), threshold, settings.fixed_precision, settings.calibration_bins
    )


def run(
    model: torch.nn.Module,
    tokenize: Tokenize,
    prefix: Sequence[int],
    suffix: Sequence[int],
    pad_id: int,
    config: DetectorConfig,
    settings: EvalConfig,
    seed: int,
    train_rows: list[Row],
    val_rows: list[Row],
    out: Path,
    smoke: int | None = None,
    resume: bool = False,
) -> dict[str, Any]:
    """Train and evaluate on validation data. The test set is never read here."""
    started = time.perf_counter()
    train_rows = select_sources(train_rows, config.sources)
    if smoke:
        train_rows = smoke_subset(train_rows, smoke, seed)
        val_rows = smoke_subset(val_rows, smoke // 2, seed)

    def prepare(rows: list[Row]) -> tuple[list[dict[str, object]], int]:
        return encode_rows(rows, tokenize, prefix, suffix, config.max_length, config.truncation)

    train_examples, train_cut = prepare(train_rows)
    val_examples, val_cut = prepare(val_rows)

    positives = sum(row["label"] for row in train_rows)
    loss_fn = make_loss(config.loss, (len(train_rows) - positives) / positives, config.focal_gamma)
    fields = TrainConfig.model_fields.keys() - {"seed", "epochs"}
    train_config = TrainConfig(
        **{name: getattr(config, name) for name in fields},
        epochs=1 if smoke else config.epochs,
        seed=seed,
    )

    out.mkdir(parents=True, exist_ok=True)
    (out / "config.json").write_text(
        json.dumps({**config.model_dump(), "seed": seed, "smoke": smoke}, indent=2),
        encoding="utf-8",
    )
    history = train(
        model,
        FunctionDataset(train_examples),
        FunctionDataset(val_examples),
        loss_fn,
        train_config,
        out,
        pad_id=pad_id,
        resume=resume and (out / "last.pt").exists(),
    )
    (out / "history.json").write_text(history.model_dump_json(indent=2), encoding="utf-8")

    # `train` leaves the last weights in the model. Evaluate the best ones.
    best = torch.load(out / "best.pt", map_location="cpu", weights_only=True)
    model.load_state_dict(best["model"])
    scores = predict(model, val_examples, config.batch_size, pad_id)

    realistic = [
        (row["label"], score)
        for row, score in zip(val_rows, scores, strict=True)
        if row.get("realistic")
    ]
    chosen_from = realistic if len({label for label, _ in realistic}) == 2 else None
    if chosen_from is None:  # only possible for a tiny smoke subset
        chosen_from = [(row["label"], s) for row, s in zip(val_rows, scores, strict=True)]
    threshold = best_threshold([y for y, _ in chosen_from], [s for _, s in chosen_from])

    with (out / "val_scores.jsonl").open("w", encoding="utf-8", newline="\n") as handle:
        for row, score in zip(val_rows, scores, strict=True):
            handle.write(json.dumps({"id": row["id"], "score": score}) + "\n")
    metrics = {
        "split": "val",
        "seed": seed,
        "smoke": smoke,
        "loss": config.loss,
        "sources": config.sources,
        "truncation": config.truncation,
        "threshold": threshold,
        "train_samples": len(train_rows),
        "train_truncated": train_cut,
        "val_samples": len(val_rows),
        "val_truncated": val_cut,
        "best_val_pr_auc": max(history.val_pr_auc),
        "seconds_this_session": round(time.perf_counter() - started, 1),
        "device": str(next(model.parameters()).device),
        "metrics": evaluate(val_rows, scores, threshold, settings),
    }
    (out / "metrics.json").write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")
    return metrics
