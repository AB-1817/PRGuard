"""The Action installs only some dependencies. Its code must not need the others."""

import subprocess
import sys

import pytest

TRAINING_ONLY = [
    "libcst", "datasketch", "sklearn", "pyarrow", "torch", "transformers", "peft", "trl",
    "datasets", "mlflow", "onnx", "pytest",
]  # fmt: skip


@pytest.mark.parametrize(
    ("module", "also_missing"),
    [
        # The review job has the `llm` and `detector` extras.
        ("prguard.cli", []),
        ("prguard.detector.onnx_detector", []),
        # The posting job has the base dependencies only.
        ("prguard.github.post", ["llama_cpp", "huggingface_hub", "onnxruntime", "tokenizers",
                                 "numpy"]),
    ],
)  # fmt: skip
def test_imports_without_the_other_extras(module: str, also_missing: list[str]) -> None:
    code = (
        "import sys\n"
        f"for name in {TRAINING_ONLY + also_missing!r}:\n"
        "    sys.modules[name] = None\n"  # makes `import name` raise ImportError
        f"import {module}\n"
    )
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
