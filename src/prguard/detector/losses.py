"""The two losses compared in the experiments."""

from collections.abc import Callable
from functools import partial

import torch
from torch.nn import functional as F

Loss = Callable[[torch.Tensor, torch.Tensor], torch.Tensor]


def focal_loss(logits: torch.Tensor, labels: torch.Tensor, gamma: float) -> torch.Tensor:
    """Cross entropy that counts easy examples less."""
    bce = F.binary_cross_entropy_with_logits(logits, labels, reduction="none")
    probability_of_truth = torch.exp(-bce)
    return ((1 - probability_of_truth) ** gamma * bce).mean()


def make_loss(name: str, positive_weight: float, focal_gamma: float) -> Loss:
    """`positive_weight` is (number of clean) / (number of buggy) in the training set."""
    if name == "bce":
        weight = torch.tensor(positive_weight)

        def weighted(logits: torch.Tensor, labels: torch.Tensor) -> torch.Tensor:
            return F.binary_cross_entropy_with_logits(
                logits, labels, pos_weight=weight.to(logits.device)
            )

        return weighted
    if name == "focal":
        return partial(focal_loss, gamma=focal_gamma)
    raise ValueError(f"unknown loss: {name}")
