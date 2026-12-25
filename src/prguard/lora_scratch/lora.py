"""LoRA for one linear layer, written by hand. An exercise: see docs/learn/LORA.md.

This is for learning and testing. The real fine-tuning run uses `peft`.
"""

import torch
from torch import nn


class LoRALinear(nn.Module):
    """A frozen `nn.Linear` plus a trainable low-rank update.

    output = base(x) + (alpha / rank) * dropout(x) @ A^T @ B^T

    Attributes the tests rely on:
      base    the wrapped layer; its weight and bias never receive gradients
      lora_a  nn.Parameter of shape (rank, in_features)
      lora_b  nn.Parameter of shape (out_features, rank)
      merged  True while the update has been added into base.weight
    """

    def __init__(self, base: nn.Linear, rank: int, alpha: float, dropout: float = 0.0) -> None:
        super().__init__()
        raise NotImplementedError("your code here")

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        raise NotImplementedError("your code here")

    def merge(self) -> None:
        """Add the update into `base.weight`. Calling it twice must not add it twice."""
        raise NotImplementedError("your code here")

    def unmerge(self) -> None:
        """Take the update out of `base.weight` again."""
        raise NotImplementedError("your code here")
