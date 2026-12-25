"""The trained detector, run on the CPU with ONNX Runtime.

A detector directory holds `detector.json`, `tokenizer.json` and the ONNX model, as written by
`scripts/export_detector.py`.
"""

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from prguard.data.code import dedent
from prguard.detector.encoding import encode
from prguard.diff.extract import ChangedFunction


class OnnxDetector:
    def __init__(self, directory: Path, threads: int = 4) -> None:
        import onnxruntime
        from tokenizers import Tokenizer

        info = json.loads((directory / "detector.json").read_text(encoding="utf-8"))
        self.version: str = info["version"]
        self.threshold: float = info["threshold"]
        self._max_length: int = info["max_length"]
        self._window = info["truncation"] == "window"
        self._prefix: list[int] = info["prefix"]
        self._suffix: list[int] = info["suffix"]
        self._tokenizer = Tokenizer.from_file(str(directory / "tokenizer.json"))
        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = threads
        self._session: Any = onnxruntime.InferenceSession(
            str(directory / info["model_file"]), options, providers=["CPUExecutionProvider"]
        )

    def _tokenize(self, text: str) -> list[int]:
        return list(self._tokenizer.encode(text, add_special_tokens=False).ids)

    def score(self, functions: Sequence[ChangedFunction]) -> list[float]:
        import numpy as np

        scores = []
        for function in functions:
            focus = (
                [line - function.start_line + 1 for line in function.changed_lines]
                if self._window
                else []
            )
            # Training code was dedented, so methods have to be dedented too.
            ids, _ = encode(
                dedent(function.code),
                self._tokenize,
                self._prefix,
                self._suffix,
                self._max_length,
                focus,
            )
            logit = self._session.run(
                None,
                {
                    "input_ids": np.array([ids], dtype=np.int64),
                    "attention_mask": np.ones((1, len(ids)), dtype=np.int64),
                },
            )[0]
            scores.append(float(1 / (1 + np.exp(-logit[0]))))
        return scores
