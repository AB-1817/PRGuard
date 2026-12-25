"""Tests for the LoRA exercise. They fail until `LoRALinear` is written.

Run: uv run --extra train pytest tests/exercises -q
"""

import pytest

torch = pytest.importorskip("torch")
from torch import nn  # noqa: E402

from prguard.lora_scratch.lora import LoRALinear  # noqa: E402

RANK, ALPHA = 4, 8.0


def layer(dropout: float = 0.0) -> tuple[nn.Linear, LoRALinear]:
    torch.manual_seed(0)
    base = nn.Linear(16, 8)
    return base, LoRALinear(base, RANK, ALPHA, dropout)


def train_a_little(model: nn.Module, steps: int = 3) -> None:
    optimizer = torch.optim.SGD([p for p in model.parameters() if p.requires_grad], lr=0.1)
    x = torch.randn(32, 16)
    for _ in range(steps):
        optimizer.zero_grad()
        model(x).pow(2).mean().backward()
        optimizer.step()


def test_shapes() -> None:
    _, model = layer()
    assert model.lora_a.shape == (RANK, 16) and model.lora_b.shape == (8, RANK)


def test_output_is_unchanged_at_initialisation() -> None:
    base, model = layer()
    x = torch.randn(5, 16)
    assert torch.equal(model(x), base(x))


def test_only_a_and_b_receive_gradients() -> None:
    _, model = layer()
    train_a_little(model, steps=1)  # B leaves zero, so A gets a gradient on the next pass
    model(torch.randn(4, 16)).sum().backward()
    assert model.base.weight.grad is None and model.base.bias.grad is None
    assert model.lora_a.grad.abs().sum() > 0 and model.lora_b.grad.abs().sum() > 0
    trainable = {name for name, p in model.named_parameters() if p.requires_grad}
    assert trainable == {"lora_a", "lora_b"}


def test_merged_output_equals_unmerged_output() -> None:
    _, model = layer()
    train_a_little(model)
    x = torch.randn(5, 16)
    before, weight = model(x), model.base.weight.detach().clone()
    model.merge()
    model.merge()  # a second time must change nothing
    assert model.merged and not torch.allclose(model.base.weight, weight)
    assert torch.allclose(model(x), before, atol=1e-6)
    model.unmerge()
    assert not model.merged and torch.allclose(model.base.weight, weight, atol=1e-6)
    assert torch.allclose(model(x), before, atol=1e-6)


def test_dropout_only_acts_on_the_update_and_only_in_training() -> None:
    base, model = layer(dropout=0.5)
    x = torch.randn(64, 16)
    assert torch.equal(model(x), base(x))  # B is zero, so dropping inputs of the update is free
    train_a_little(model)
    model.train()
    assert not torch.equal(model(x), model(x))
    model.eval()
    assert torch.equal(model(x), model(x))


def test_matches_peft_when_the_weights_are_copied() -> None:
    peft = pytest.importorskip("peft")
    _, mine = layer()
    train_a_little(mine)
    theirs = peft.get_peft_model(
        nn.Sequential(nn.Linear(16, 8)),
        peft.LoraConfig(r=RANK, lora_alpha=ALPHA, target_modules=["0"]),
    )
    wrapped = theirs.base_model.model[0]
    with torch.no_grad():
        wrapped.base_layer.weight.copy_(mine.base.weight)
        wrapped.base_layer.bias.copy_(mine.base.bias)
        wrapped.lora_A["default"].weight.copy_(mine.lora_a)
        wrapped.lora_B["default"].weight.copy_(mine.lora_b)
    theirs.eval()
    mine.eval()
    x = torch.randn(5, 16)
    assert torch.allclose(mine(x), theirs(x), atol=1e-6)
