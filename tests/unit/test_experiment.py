"""The whole detector path on a tiny random model: train, export, quantize, score."""

from pathlib import Path

import pytest

torch = pytest.importorskip("torch")
transformers = pytest.importorskip("transformers")
pytest.importorskip("sklearn")

from prguard.detector.data import encode_rows, focus_lines, smoke_subset  # noqa: E402
from prguard.detector.experiment import DetectorConfig, EvalConfig, predict, run  # noqa: E402
from prguard.detector.model import BugDetector  # noqa: E402
from prguard.detector.train import collate  # noqa: E402
from prguard.diff.extract import ChangedFunction  # noqa: E402

WORDS = ["<pad>", "<unk>", "def", "f", "(", "x", ")", ":", "return", "+", "-", "1"]


def tokenize(text: str) -> list[int]:
    return [WORDS.index(word) if word in WORDS else 1 for word in text.split()]


def rows(count: int) -> list[dict]:
    out = []
    for n in range(count):
        for label, sign in ((1, "-"), (0, "+")):
            out.append(
                {
                    "id": f"{n}-{label}",
                    "pair_id": str(n),
                    "source": "mined",
                    "label": label,
                    "code": f"def f ( x ) :\n    return x {sign} 1",
                    "realistic": True,
                }
            )
    return out


def tiny_model() -> BugDetector:
    torch.manual_seed(0)
    config = transformers.RobertaConfig(
        vocab_size=len(WORDS),
        hidden_size=16,
        num_hidden_layers=1,
        num_attention_heads=2,
        intermediate_size=32,
        max_position_embeddings=64,
        pad_token_id=0,
        attn_implementation="eager",
    )
    return BugDetector(transformers.RobertaModel(config, add_pooling_layer=False), 16, 0.0)


CONFIG = DetectorConfig(
    model="tiny", revision="none", max_length=32, truncation="head", dropout=0.0, loss="bce",
    focal_gamma=2.0, sources=["mined"], epochs=2, batch_size=4, accumulation_steps=1,
    learning_rate=1e-2, weight_decay=0.0, warmup_fraction=0.0, max_grad_norm=1.0, patience=5,
    seeds=[0], amp=False,
)  # fmt: skip
SETTINGS = EvalConfig(fixed_precision=0.5, calibration_bins=10, seed=0)


def test_focus_lines_do_not_depend_on_the_label() -> None:
    focus = focus_lines(rows(1))
    assert focus["0-1"] == focus["0-0"] == [2]


def test_smoke_subset_keeps_both_labels() -> None:
    assert sorted(r["label"] for r in smoke_subset(rows(10), 6, seed=1)) == [0, 0, 0, 1, 1, 1]


def test_window_truncation_counts_cuts() -> None:
    _, cut = encode_rows(rows(1), tokenize, [1], [1], 6, "window")
    assert cut == 2


def test_predict_keeps_the_order_of_the_examples() -> None:
    lengths = (9, 2, 7, 3, 11, 5)
    examples = [{"input_ids": [2 + (n + k) % 9 for k in range(n)], "label": 0} for n in lengths]
    model = tiny_model()
    one_by_one = [predict(model, [example], 1, 0)[0] for example in examples]
    assert len(set(one_by_one)) == len(lengths)
    assert predict(model, examples, 4, 0) == pytest.approx(one_by_one, abs=1e-5)


def test_train_export_and_score(tmp_path: Path) -> None:
    pytest.importorskip("onnx")
    onnxruntime = pytest.importorskip("onnxruntime")
    tokenizers = pytest.importorskip("tokenizers")
    from prguard.detector.export import export_onnx, quantize, write_metadata
    from prguard.detector.onnx_detector import OnnxDetector

    model = tiny_model()
    data = rows(8)
    metrics = run(model, tokenize, [1], [1], 0, CONFIG, SETTINGS, 0, data, data, tmp_path / "run")
    assert metrics["metrics"]["mined"]["n"] == 16
    assert (tmp_path / "run" / "best.pt").exists()

    out = tmp_path / "export"
    out.mkdir()
    export_onnx(model, out / "model.onnx")
    quantize(out / "model.onnx", out / "model.int8.onnx")
    vocabulary = {word: index for index, word in enumerate(WORDS)}
    tokenizer = tokenizers.Tokenizer(tokenizers.models.WordLevel(vocabulary, unk_token="<unk>"))
    tokenizer.pre_tokenizer = tokenizers.pre_tokenizers.WhitespaceSplit()
    tokenizer.save(str(out / "tokenizer.json"))

    examples, _ = encode_rows(data[:2], tokenize, [1], [1], 32, "head")
    expected = predict(model, examples, 2, 0)
    session = onnxruntime.InferenceSession(str(out / "model.onnx"))
    assert [i.name for i in session.get_inputs()] == ["input_ids", "attention_mask"]

    # A padded batch of another size than the traced one must still match PyTorch.
    batch = collate([{"input_ids": [1, 2, 3], "label": 0}, {"input_ids": [2] * 20, "label": 1}], 0)
    feed = {name: batch[name].numpy() for name in ("input_ids", "attention_mask")}
    with torch.no_grad():
        direct = model.eval()(batch["input_ids"], batch["attention_mask"])
    assert session.run(None, feed)[0] == pytest.approx(direct.numpy(), abs=1e-4)

    write_metadata(out, "tiny", 0.5, 32, "head", [1], [1], "model.onnx")
    # An indented method, as it appears in a file: the runtime has to dedent it.
    function = ChangedFunction(
        "a.py", "C.f", 5, 6, "    def f ( x ) :\n        return x - 1", (6,), False, False
    )
    detector = OnnxDetector(out)
    assert detector.threshold == 0.5
    assert detector.score([function]) == pytest.approx([expected[0]], abs=1e-4)
