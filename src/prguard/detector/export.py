"""Export a trained detector to ONNX and quantize it to int8."""

import json
from pathlib import Path

import torch


def export_onnx(model: torch.nn.Module, path: Path) -> None:
    model.eval()
    # Any ids work for tracing; both axes are declared dynamic. The example holds padding, so
    # that the trace keeps the code path that applies the attention mask.
    ids = torch.ones((2, 8), dtype=torch.long)
    mask = torch.ones_like(ids)
    mask[1, 5:] = 0
    torch.onnx.export(
        model,
        (ids, mask),
        str(path),
        input_names=["input_ids", "attention_mask"],
        output_names=["logits"],
        dynamic_axes={
            "input_ids": {0: "batch", 1: "length"},
            "attention_mask": {0: "batch", 1: "length"},
            "logits": {0: "batch"},
        },
        opset_version=17,
        dynamo=False,
    )


def quantize(source: Path, target: Path) -> None:
    from onnxruntime.quantization import QuantType, quantize_dynamic

    quantize_dynamic(str(source), str(target), weight_type=QuantType.QInt8)


def write_metadata(
    directory: Path,
    version: str,
    threshold: float,
    max_length: int,
    truncation: str,
    prefix: list[int],
    suffix: list[int],
    model_file: str,
) -> None:
    content = {
        "version": version,
        "threshold": threshold,
        "max_length": max_length,
        "truncation": truncation,
        "prefix": prefix,
        "suffix": suffix,
        "model_file": model_file,
    }
    (directory / "detector.json").write_text(json.dumps(content, indent=2), encoding="utf-8")
