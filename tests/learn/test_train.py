"""Tests for the training loop you write. They use a tiny model, so no download is needed.

Run: uv run pytest tests/learn
"""

import random
from pathlib import Path

import pytest

torch = pytest.importorskip("torch")
from torch import nn  # noqa: E402

from prguard.detector import train as T  # noqa: E402
from prguard.detector.losses import make_loss  # noqa: E402


class Tiny(nn.Module):
    def __init__(self, dropout: float = 0.0) -> None:
        super().__init__()
        torch.manual_seed(0)
        self.embed = nn.Embedding(100, 32, padding_idx=0)
        self.norm = nn.LayerNorm(32)
        self.dropout = nn.Dropout(dropout)
        self.output = nn.Linear(32, 1)

    def forward(self, input_ids: torch.Tensor, attention_mask: torch.Tensor) -> torch.Tensor:
        mask = attention_mask.unsqueeze(-1).float()
        pooled = (self.embed(input_ids) * mask).sum(1) / mask.sum(1)
        return self.output(self.dropout(self.norm(pooled))).squeeze(-1)


def examples(n: int, seed: int = 1) -> list[dict]:
    rng = random.Random(seed)
    return [
        {"input_ids": [rng.randrange(1, 100) for _ in range(rng.randrange(3, 9))], "label": i % 2}
        for i in range(n)
    ]


def config(**changes: object) -> "T.TrainConfig":
    values: dict = dict(
        epochs=2, batch_size=4, accumulation_steps=1, learning_rate=1e-2, weight_decay=0.01,
        warmup_fraction=0.1, max_grad_norm=1.0, patience=100, seed=0, amp=False,
    )  # fmt: skip
    return T.TrainConfig(**(values | changes))


LOSS = make_loss("bce", 1.0, 2.0)


def run(model: nn.Module, data: list, cfg: "T.TrainConfig", folder: Path, **kwargs: object):
    dataset = T.FunctionDataset(data)
    return T.train(model, dataset, dataset, LOSS, cfg, folder, **kwargs)


def assert_same_weights(a: nn.Module, b: nn.Module, tolerance: float = 1e-5) -> None:
    for (name, x), y in zip(a.named_parameters(), b.parameters(), strict=True):
        assert torch.allclose(x, y, atol=tolerance), name


# Step 1: data
def test_dataset_returns_its_examples() -> None:
    data = examples(3)
    dataset = T.FunctionDataset(data)
    assert len(dataset) == 3
    assert dataset[1] == data[1]


def test_collate_pads_to_the_longest_in_the_batch() -> None:
    batch = T.collate(
        [{"input_ids": [5, 6, 7], "label": 1}, {"input_ids": [8], "label": 0}], pad_id=9
    )
    assert batch["input_ids"].tolist() == [[5, 6, 7], [8, 9, 9]]
    assert batch["attention_mask"].tolist() == [[1, 1, 1], [1, 0, 0]]
    assert batch["labels"].tolist() == [1.0, 0.0]
    assert batch["input_ids"].dtype == torch.long
    assert batch["labels"].dtype == torch.float32


# Step 2: optimizer and schedule
def test_no_weight_decay_on_bias_and_layernorm() -> None:
    model = Tiny()
    optimizer = T.build_optimizer(model, 1e-3, 0.1)
    decay = {id(p): g["weight_decay"] for g in optimizer.param_groups for p in g["params"]}
    assert len(decay) == len(list(model.parameters()))
    assert decay[id(model.output.weight)] == 0.1
    assert decay[id(model.embed.weight)] == 0.1
    assert decay[id(model.output.bias)] == 0.0
    assert decay[id(model.norm.weight)] == 0.0
    assert decay[id(model.norm.bias)] == 0.0


@pytest.mark.parametrize(("step", "factor"), [(0, 0.0), (5, 0.5), (10, 1.0), (55, 0.5), (100, 0.0)])
def test_warmup_then_linear_decay(step: int, factor: float) -> None:
    assert T.lr_factor(step, warmup_steps=10, total_steps=100) == pytest.approx(factor)


def test_schedule_never_goes_negative() -> None:
    assert T.lr_factor(120, warmup_steps=10, total_steps=100) == 0.0


# Step 3: the loop
def test_can_overfit_32_samples(tmp_path: Path) -> None:
    model, data = Tiny(), examples(32)
    history = run(model, data, config(epochs=60, batch_size=8, weight_decay=0.0), tmp_path)
    batch = T.collate(data, 0)
    model.eval()
    with torch.no_grad():
        predicted = model(batch["input_ids"], batch["attention_mask"]) > 0
    assert (predicted.float() == batch["labels"]).all()
    assert history.train_loss[-1] < history.train_loss[0]


def test_accumulation_matches_a_larger_batch(tmp_path: Path) -> None:
    data = examples(16)
    big, small = Tiny(), Tiny()
    run(big, data, config(batch_size=8, accumulation_steps=1), tmp_path / "big")
    run(small, data, config(batch_size=4, accumulation_steps=2), tmp_path / "small")
    assert_same_weights(big, small)


def test_counts_optimizer_steps(tmp_path: Path) -> None:
    history = run(Tiny(), examples(16), config(batch_size=4, accumulation_steps=2), tmp_path)
    assert history.global_step == 4  # 4 batches -> 2 steps per epoch, 2 epochs


def test_stops_early_when_nothing_improves(tmp_path: Path) -> None:
    history = run(Tiny(), examples(16), config(epochs=20, learning_rate=0.0, patience=2), tmp_path)
    assert history.stopped_early
    assert len(history.val_pr_auc) == 3  # the first epoch, then two without improvement


# Step 4: checkpoints
def test_checkpoint_contents(tmp_path: Path) -> None:
    run(Tiny(), examples(16), config(epochs=1), tmp_path)
    saved = torch.load(tmp_path / "last.pt", weights_only=False)
    assert {"model", "optimizer", "scheduler", "scaler", "step", "rng"} <= set(saved)


@pytest.mark.parametrize("stop", [3, 4])  # in the middle of an epoch, and at its end
def test_resume_matches_an_uninterrupted_run(tmp_path: Path, stop: int) -> None:
    data, cfg = examples(16), config(epochs=3)
    straight = Tiny(dropout=0.3)
    torch.manual_seed(cfg.seed)
    expected = run(straight, data, cfg, tmp_path / "straight")

    first = Tiny(dropout=0.3)
    torch.manual_seed(cfg.seed)
    run(first, data, cfg, tmp_path / "resumed", stop_after_steps=stop)
    torch.manual_seed(12345)  # a new process would have different random state
    second = Tiny(dropout=0.3)
    resumed = run(second, data, cfg, tmp_path / "resumed", resume=True)

    assert_same_weights(straight, second)
    assert resumed.global_step == expected.global_step
    assert resumed.val_pr_auc == pytest.approx(expected.val_pr_auc)
