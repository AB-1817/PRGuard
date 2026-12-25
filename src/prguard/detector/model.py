"""UniXcoder encoder with one linear output."""

from typing import Any

import torch
from torch import nn


class BugDetector(nn.Module):
    def __init__(self, encoder: nn.Module, hidden_size: int, dropout: float) -> None:
        super().__init__()
        self.encoder = encoder
        self.dropout = nn.Dropout(dropout)
        self.output = nn.Linear(hidden_size, 1)

    def forward(self, input_ids: torch.Tensor, attention_mask: torch.Tensor) -> torch.Tensor:
        """Return one logit per row of the batch."""
        hidden = self.encoder(input_ids=input_ids, attention_mask=attention_mask).last_hidden_state
        mask = attention_mask.unsqueeze(-1).to(hidden.dtype)
        pooled = (hidden * mask).sum(1) / mask.sum(1).clamp(min=1)  # ignore padding
        logits: torch.Tensor = self.output(self.dropout(pooled)).squeeze(-1)
        return logits


def load_detector(model: str, revision: str, dropout: float) -> BugDetector:
    from transformers import AutoModel

    encoder: Any = AutoModel.from_pretrained(model, revision=revision)
    return BugDetector(encoder, encoder.config.hidden_size, dropout)


def unixcoder_affixes(tokenizer: Any) -> tuple[list[int], list[int]]:
    """UniXcoder's encoder-only input is `<s> <encoder-only> </s> code </s>`."""
    mode = tokenizer.convert_tokens_to_ids("<encoder-only>")
    if mode == tokenizer.unk_token_id:
        raise ValueError("tokenizer has no <encoder-only> token")
    return [tokenizer.cls_token_id, mode, tokenizer.sep_token_id], [tokenizer.sep_token_id]
