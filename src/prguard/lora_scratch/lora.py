"""LoRA for one linear layer, written by hand. An exercise: see docs/learn/LORA.md.

This is for learning and testing. The real fine-tuning run uses `peft`.
"""

import math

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
        self.base = base
        for param in self.base.parameters():
            param.requires_grad_(False)
        self.rank = rank
        self.alpha = alpha
        self.scale = alpha / rank
        self.dropout = nn.Dropout(p=dropout) if dropout > 0.0 else nn.Identity()
        self.lora_a = nn.Parameter(
            torch.empty(rank, base.in_features, device=base.weight.device, dtype=base.weight.dtype)
        )
        nn.init.kaiming_uniform_(self.lora_a, a=math.sqrt(5))
        self.lora_b = nn.Parameter(
            torch.zeros(base.out_features, rank, device=base.weight.device, dtype=base.weight.dtype)
        )
        self.merged = False

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        base_out: torch.Tensor = self.base(x)
        if self.merged:
            return base_out
        update: torch.Tensor = (self.dropout(x) @ self.lora_a.t() @ self.lora_b.t()) * self.scale
        return base_out + update

    def merge(self) -> None:
        """Add the update into `base.weight`. Calling it twice must not add it twice."""
        if self.merged:
            return
        with torch.no_grad():
            self.base.weight.add_((self.lora_b @ self.lora_a) * self.scale)
        self.merged = True

    def unmerge(self) -> None:
        """Take the update out of `base.weight` again."""
        if not self.merged:
            return
        with torch.no_grad():
            self.base.weight.sub_((self.lora_b @ self.lora_a) * self.scale)
        self.merged = False
