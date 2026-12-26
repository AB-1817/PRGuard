"""Export the trained detector and measure what the export changes.

Writes runs/<name>/export/ and results/detector_export.json: PR-AUC, file size and CPU latency
for PyTorch, ONNX and int8 ONNX. Latency is for the machine this runs on. The int8 file is
shipped only if it ranks validation data nearly as well as the full one.

Usage: uv run --extra train --extra export python scripts/export_detector.py --run runs/focal-both
"""

import argparse
import json
import platform
import statistics
import time
from collections.abc import Callable
from pathlib import Path

import numpy as np
import torch
import yaml
from train_detector import ROOT, build

from prguard.detector.data import encode_rows, smoke_subset
from prguard.detector.experiment import DetectorConfig, EvalConfig, evaluate, predict, read_rows
from prguard.detector.export import export_onnx, quantize, write_metadata
from prguard.detector.model import unixcoder_affixes

LATENCY_SAMPLES = 100
MAX_LOSS = 0.02  # PR-AUC that int8 may cost on any validation subset


def file_to_ship(variants: dict) -> str:
    full, small = variants["onnx"]["metrics"], variants["onnx_int8"]["metrics"]
    worst = max(full[subset]["pr_auc"] - small[subset]["pr_auc"] for subset in full)
    return "model.int8.onnx" if worst <= MAX_LOSS else "model.onnx"


def latency(score_one: Callable[[list[int]], float], examples: list[dict]) -> dict[str, float]:
    times = []
    for example in examples[:LATENCY_SAMPLES]:
        started = time.perf_counter()
        score_one(example["input_ids"])
        times.append((time.perf_counter() - started) * 1000)
    return {
        "median_ms": round(statistics.median(times), 1),
        "p95_ms": round(float(np.percentile(times, 95)), 1),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--samples", type=int, help="score only N validation samples")
    parser.add_argument("--threads", type=int, default=4)
    args = parser.parse_args()
    import onnxruntime

    saved = json.loads((args.run / "config.json").read_text(encoding="utf-8"))
    seed, _ = saved.pop("seed"), saved.pop("smoke")
    config = DetectorConfig.model_validate(saved)
    settings = EvalConfig.model_validate(
        yaml.safe_load((ROOT / "configs" / "eval.yaml").read_text(encoding="utf-8"))
    )
    threshold = json.loads((args.run / "metrics.json").read_text(encoding="utf-8"))["threshold"]

    torch.set_num_threads(args.threads)
    model, tokenizer = build(config, seed)
    model = model.to("cpu")
    weights = torch.load(args.run / "best.pt", map_location="cpu", weights_only=True)
    model.load_state_dict(weights["model"])
    model.eval()
    prefix, suffix = unixcoder_affixes(tokenizer)

    def tokenize(text: str) -> list[int]:
        return list(tokenizer.encode(text, add_special_tokens=False))

    rows = read_rows(ROOT / "data" / "processed" / "val.parquet")
    if args.samples:
        rows = smoke_subset(rows, args.samples, settings.seed)
    examples, _ = encode_rows(rows, tokenize, prefix, suffix, config.max_length, config.truncation)

    out = args.run / "export"
    out.mkdir(exist_ok=True)
    tokenizer.save_pretrained(out)
    if not (out / "tokenizer.json").exists():
        raise SystemExit("the tokenizer has no tokenizer.json, which the runtime needs")
    export_onnx(model, out / "model.onnx")
    quantize(out / "model.onnx", out / "model.int8.onnx")

    report: dict = {
        "run": args.run.name,
        "val_samples": len(rows),
        "threshold": threshold,
        "cpu": platform.processor() or platform.machine(),
        "threads": args.threads,
        "variants": {},
    }

    def torch_one(ids: list[int]) -> float:
        with torch.no_grad():
            row = torch.tensor([ids])
            return float(torch.sigmoid(model(row, torch.ones_like(row)))[0])

    scores = predict(model, examples, config.batch_size, tokenizer.pad_token_id)
    report["variants"]["pytorch"] = {
        "size_mb": round((args.run / "best.pt").stat().st_size / 2**20, 1),
        "latency": latency(torch_one, examples),
        "metrics": evaluate(rows, scores, threshold, settings),
    }

    for name, file in (("onnx", "model.onnx"), ("onnx_int8", "model.int8.onnx")):
        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = args.threads
        session = onnxruntime.InferenceSession(
            str(out / file), options, providers=["CPUExecutionProvider"]
        )

        def one(ids: list[int], session: object = session) -> float:
            array = np.array([ids], dtype=np.int64)
            logit = session.run(  # type: ignore[attr-defined]
                None, {"input_ids": array, "attention_mask": np.ones_like(array)}
            )[0]
            return float(1 / (1 + np.exp(-logit[0])))

        variant_scores = [one(example["input_ids"]) for example in examples]
        files = [p for p in out.iterdir() if p.name == file or p.name == f"{file}.data"]
        report["variants"][name] = {
            "size_mb": round(sum(p.stat().st_size for p in files) / 2**20, 1),
            "latency": latency(one, examples),
            "max_score_change": round(
                max(abs(a - b) for a, b in zip(scores, variant_scores, strict=True)), 4
            ),
            "metrics": evaluate(rows, variant_scores, threshold, settings),
        }

    report["shipped"] = file_to_ship(report["variants"])
    write_metadata(
        out,
        version=f"unixcoder:{args.run.name}",
        threshold=threshold,
        max_length=config.max_length,
        truncation=config.truncation,
        prefix=prefix,
        suffix=suffix,
        model_file=report["shipped"],
    )
    path = ROOT / "results" / "detector_export.json"
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
