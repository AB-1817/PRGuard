"""The training loop. This file is yours to write; see docs/learn/TRAINING_LOOP.md.

Keep the names and signatures: `tests/learn/test_train.py` uses them.
An example is a dict: {"input_ids": list[int], "label": int}.
"""

from collections.abc import Sequence
from pathlib import Path

import torch
from pydantic import BaseModel
from torch import nn
from torch.utils.data import Dataset

from prguard.detector.losses import Loss

Example = dict[str, object]


class TrainConfig(BaseModel):
    epochs: int
    batch_size: int
    accumulation_steps: int
    learning_rate: float
    weight_decay: float
    warmup_fraction: float
    max_grad_norm: float
    patience: int
    seed: int
    amp: bool  # mixed precision; only has an effect on a GPU


class History(BaseModel):
    train_loss: list[float]  # one mean loss per finished epoch
    val_pr_auc: list[float]  # one value per finished epoch
    global_step: int  # optimizer steps taken
    stopped_early: bool


class FunctionDataset(Dataset[Example]):
    def __init__(self, examples: Sequence[Example]) -> None:
        raise NotImplementedError

    def __len__(self) -> int:
        raise NotImplementedError

    def __getitem__(self, index: int) -> Example:
        raise NotImplementedError


def collate(batch: list[Example], pad_id: int) -> dict[str, torch.Tensor]:
    """Return "input_ids" [B, L], "attention_mask" [B, L] and float "labels" [B].

    L is the longest sequence in this batch, not the model maximum.
    """
    raise NotImplementedError


def build_optimizer(
    model: nn.Module, learning_rate: float, weight_decay: float
) -> torch.optim.AdamW:
    """AdamW with two groups: biases and LayerNorm weights get no weight decay."""
    raise NotImplementedError


def lr_factor(step: int, warmup_steps: int, total_steps: int) -> float:
    """Multiplier for the learning rate: 0 up to 1 over warmup, then linearly down to 0."""
    raise NotImplementedError


def train(
    model: nn.Module,
    train_data: Dataset[Example],
    val_data: Dataset[Example],
    loss_fn: Loss,
    config: TrainConfig,
    checkpoint_dir: Path,
    pad_id: int = 0,
    stop_after_steps: int | None = None,
    resume: bool = False,
) -> History:
    """Train with early stopping on validation PR-AUC.

    `checkpoint_dir / "last.pt"` holds "model", "optimizer", "scheduler", "scaler",
    "step" and "rng", plus whatever else you need to resume. `stop_after_steps` saves and
    returns after that many optimizer steps, which imitates an interrupted Kaggle session.
    """
    raise NotImplementedError
