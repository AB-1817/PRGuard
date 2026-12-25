"""The detector's training loop, in plain PyTorch.

An example is a dict: {"input_ids": list[int], "label": int}.
docs/learn/TRAIN_EXPLAINED.md explains this file block by block.
"""

import math
from collections.abc import Sequence
from functools import partial
from pathlib import Path
from typing import Any, cast

import torch
from pydantic import BaseModel
from sklearn.metrics import average_precision_score
from torch import nn
from torch.utils.data import DataLoader, Dataset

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
        self.examples = list(examples)

    def __len__(self) -> int:
        return len(self.examples)

    def __getitem__(self, index: int) -> Example:
        return self.examples[index]


def collate(batch: list[Example], pad_id: int) -> dict[str, torch.Tensor]:
    """Return "input_ids" [B, L], "attention_mask" [B, L] and float "labels" [B].

    L is the longest sequence in this batch, not the model maximum.
    """
    sequences = [cast(list[int], example["input_ids"]) for example in batch]
    longest = max(len(ids) for ids in sequences)
    padded = [ids + [pad_id] * (longest - len(ids)) for ids in sequences]
    mask = [[1] * len(ids) + [0] * (longest - len(ids)) for ids in sequences]
    return {
        "input_ids": torch.tensor(padded, dtype=torch.long),
        "attention_mask": torch.tensor(mask, dtype=torch.long),
        "labels": torch.tensor([example["label"] for example in batch], dtype=torch.float32),
    }


def build_optimizer(
    model: nn.Module, learning_rate: float, weight_decay: float
) -> torch.optim.AdamW:
    """AdamW with two groups: biases and LayerNorm weights get no weight decay."""
    # Biases and LayerNorm weights are vectors; the weights worth decaying are matrices.
    parameters = [p for p in model.parameters() if p.requires_grad]
    groups = [
        {"params": [p for p in parameters if p.ndim > 1], "weight_decay": weight_decay},
        {"params": [p for p in parameters if p.ndim <= 1], "weight_decay": 0.0},
    ]
    return torch.optim.AdamW(groups, lr=learning_rate)


def lr_factor(step: int, warmup_steps: int, total_steps: int) -> float:
    """Multiplier for the learning rate: 0 up to 1 over warmup, then linearly down to 0."""
    if step < warmup_steps:
        return step / warmup_steps
    return max(0.0, (total_steps - step) / max(1, total_steps - warmup_steps))


def _loader(data: Dataset[Example], batches: list[list[int]], pad_id: int) -> DataLoader[Example]:
    # The private generator stops the DataLoader from drawing on the global random state,
    # which dropout uses and which has to be the same after resuming.
    return DataLoader(
        data,
        batch_sampler=batches,
        collate_fn=partial(collate, pad_id=pad_id),
        generator=torch.Generator(),
    )


def _split(indices: list[int], size: int) -> list[list[int]]:
    return [indices[i : i + size] for i in range(0, len(indices), size)]


def _logits(
    model: nn.Module, batch: dict[str, torch.Tensor], device: torch.device, amp: bool
) -> torch.Tensor:
    with torch.amp.autocast("cuda", enabled=amp):
        logits = model(batch["input_ids"].to(device), batch["attention_mask"].to(device))
    return cast(torch.Tensor, logits).float()


def _validate(
    model: nn.Module, loader: DataLoader[Example], device: torch.device, amp: bool
) -> float:
    model.eval()
    scores: list[float] = []
    labels: list[float] = []
    with torch.no_grad():
        for batch in loader:
            scores += torch.sigmoid(_logits(model, batch, device, amp)).tolist()
            labels += batch["labels"].tolist()
    model.train()
    return float(average_precision_score(labels, scores))


def _save(path: Path, content: dict[str, Any]) -> None:
    # Write to a second file first, so a session killed mid-write keeps the old checkpoint.
    temporary = path.with_suffix(".tmp")
    torch.save(content, temporary)
    temporary.replace(path)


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

    `checkpoint_dir / "last.pt"` holds everything needed to resume, and `best.pt` holds the
    weights of the best epoch. `stop_after_steps` saves and returns after that many optimizer
    steps, which imitates an interrupted Kaggle session. The caller moves the model to the GPU.
    """
    checkpoint_dir.mkdir(parents=True, exist_ok=True)
    last = checkpoint_dir / "last.pt"

    device = next(model.parameters()).device
    amp = config.amp and device.type == "cuda"

    size = len(cast(Sequence[Example], train_data))
    batches_per_epoch = math.ceil(size / config.batch_size)
    steps_per_epoch = math.ceil(batches_per_epoch / config.accumulation_steps)
    total_steps = steps_per_epoch * config.epochs
    warmup_steps = int(total_steps * config.warmup_fraction)

    optimizer = build_optimizer(model, config.learning_rate, config.weight_decay)
    scheduler = torch.optim.lr_scheduler.LambdaLR(
        optimizer, partial(lr_factor, warmup_steps=warmup_steps, total_steps=total_steps)
    )
    scaler = torch.amp.GradScaler("cuda", enabled=amp)

    val_size = len(cast(Sequence[Example], val_data))
    val_loader = _loader(val_data, _split(list(range(val_size)), config.batch_size), pad_id)

    history = History(train_loss=[], val_pr_auc=[], global_step=0, stopped_early=False)
    epoch, done, loss_sum = 0, 0, 0.0  # current epoch, batches finished in it, their loss
    best, bad_epochs = -1.0, 0

    if resume:
        saved = torch.load(last, map_location="cpu", weights_only=True)
        model.load_state_dict(saved["model"])
        optimizer.load_state_dict(saved["optimizer"])
        scheduler.load_state_dict(saved["scheduler"])
        scaler.load_state_dict(saved["scaler"])
        history = History.model_validate(saved["history"])
        epoch, done, loss_sum = saved["epoch"], saved["done"], saved["loss_sum"]
        best, bad_epochs = saved["best"], saved["bad_epochs"]
        torch.set_rng_state(saved["rng"]["cpu"])
        if device.type == "cuda":
            torch.cuda.set_rng_state_all(saved["rng"]["cuda"])

    def checkpoint() -> None:
        _save(
            last,
            {
                "model": model.state_dict(),
                "optimizer": optimizer.state_dict(),
                "scheduler": scheduler.state_dict(),
                "scaler": scaler.state_dict(),
                "step": history.global_step,
                "rng": {
                    "cpu": torch.get_rng_state(),
                    "cuda": torch.cuda.get_rng_state_all() if device.type == "cuda" else [],
                },
                "history": history.model_dump(),
                "epoch": epoch,
                "done": done,
                "loss_sum": loss_sum,
                "best": best,
                "bad_epochs": bad_epochs,
            },
        )

    model.train()
    while epoch < config.epochs and not history.stopped_early:
        # The order depends only on the seed and epoch, so a resumed run can rebuild it.
        shuffle = torch.Generator().manual_seed(config.seed + epoch)
        order = torch.randperm(size, generator=shuffle).tolist()
        remaining = _split(order, config.batch_size)[done:]
        batches = iter(_loader(train_data, remaining, pad_id))

        while done < batches_per_epoch:
            count = min(config.accumulation_steps, batches_per_epoch - done)
            optimizer.zero_grad()
            for _ in range(count):
                batch = next(batches)
                loss = loss_fn(_logits(model, batch, device, amp), batch["labels"].to(device))
                torch.autograd.backward(scaler.scale(loss / count))
                loss_sum += loss.item()
            scaler.unscale_(optimizer)
            torch.nn.utils.clip_grad_norm_(model.parameters(), config.max_grad_norm)
            scaler.step(optimizer)
            scaler.update()
            scheduler.step()
            done += count
            history.global_step += 1
            if history.global_step == stop_after_steps and done < batches_per_epoch:
                checkpoint()
                return history

        score = _validate(model, val_loader, device, amp)
        history.train_loss.append(loss_sum / batches_per_epoch)
        history.val_pr_auc.append(score)
        if score > best:
            best, bad_epochs = score, 0
            _save(checkpoint_dir / "best.pt", {"model": model.state_dict()})
        else:
            bad_epochs += 1
        history.stopped_early = bad_epochs >= config.patience
        epoch, done, loss_sum = epoch + 1, 0, 0.0
        checkpoint()
        if history.global_step == stop_after_steps:
            break

    return history
