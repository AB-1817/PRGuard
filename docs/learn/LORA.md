# Exercise: write `LoRALinear`

File: `src/prguard/lora_scratch/lora.py`
Tests: `uv run --extra train pytest tests/exercises -q` (all fail until you write it)
Time: about 1 to 2 hours.

## The idea
A linear layer has a big weight matrix `W` (out x in). Fine-tuning all of `W` needs a lot of
memory. LoRA freezes `W` and learns a small correction instead, made of two thin matrices:

    W_new = W + (alpha / rank) * B @ A      A: rank x in,   B: out x rank

With `in = out = 2048` and `rank = 16`, `W` has 4 million numbers and `A` plus `B` have 65,536.

## Hints, in order. Read one only when you are stuck.
1. In `__init__`: keep `base`, and switch off gradients for its parameters.
2. `A` and `B` are `nn.Parameter`. One of them must start at zero so that nothing changes at
   the start. Which one can start at zero and still learn? (If both are zero, neither gets a
   gradient. Think about why.)
3. Initialise the other with `nn.init.kaiming_uniform_(tensor, a=math.sqrt(5))`.
4. `forward` is the base output plus the scaled update. `torch.nn.functional.linear(x, M)`
   computes `x @ M^T`, so you can apply `A` and then `B` without forming `B @ A`.
5. Dropout goes on the input of the update only, never on the base path.
6. `merge` adds `scale * B @ A` to `base.weight` inside `torch.no_grad()`. Keep a flag, and
   make `forward` skip the update while merged, or it is counted twice.

## Questions to answer afterwards
1. Why does LoRA save memory during training but not during inference before merging?
2. What would go wrong if `B` started random instead of zero?
3. Why is the scale `alpha / rank` and not just `alpha`?
4. When would you not want to merge?
5. How does QLoRA differ from what you wrote?
