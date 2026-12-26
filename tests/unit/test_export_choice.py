import sys
from pathlib import Path

import pytest

pytest.importorskip("torch")
pytest.importorskip("transformers")
sys.path.insert(0, str(Path(__file__).parents[2] / "scripts"))

from export_detector import file_to_ship  # noqa: E402


@pytest.mark.parametrize(("small", "expected"), [(0.89, "model.int8.onnx"), (0.69, "model.onnx")])
def test_int8_is_shipped_only_if_it_ranks_nearly_as_well(small: float, expected: str) -> None:
    def metrics(value: float) -> dict:
        return {"metrics": {"mined": {"pr_auc": 0.5}, "synthetic": {"pr_auc": value}}}

    assert file_to_ship({"onnx": metrics(0.9), "onnx_int8": metrics(small)}) == expected
