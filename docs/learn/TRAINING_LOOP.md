# Exercise: write the training loop

The loop is already written (see `TRAIN_EXPLAINED.md`). To practise, rewrite it yourself.

File to edit: `src/prguard/detector/train.py`. Tests: `tests/learn/test_train.py`.

```
uv sync --extra data --extra train
uv run pytest tests/learn -x        # -x stops at the first failure
```

Work in this order, and run the tests after each step. You do not need a GPU or a download.
Send me your code whenever you want it reviewed, finished or not.

## Words used here
- **Batch:** a few examples processed together.
- **Logit:** the model's raw output. Above 0 means "probably buggy".
- **Loss:** one number saying how wrong the batch was. Lower is better.
- **Gradient:** for each weight, which direction would raise the loss. We step the other way.
- **Epoch:** one pass over all training examples.

## The core of any loop
```
for each batch:
    logits = model(...)
    loss = loss_fn(logits, labels)
    loss.backward()        # compute gradients
    optimizer.step()       # change the weights
    optimizer.zero_grad()  # otherwise gradients keep adding up
```
Get this working first, then add one feature at a time.

## Step 1: `FunctionDataset` and `collate` (tests `dataset` and `collate`)
- The dataset only stores a list and returns items from it.
- `collate`: find the longest `input_ids`, pad the others with `pad_id`, and build a mask with 1
  for real tokens and 0 for padding.

## Step 2: `build_optimizer` and `lr_factor` (tests `decay`, `warmup`, `schedule`)
- `model.named_parameters()` gives names and tensors. Think about which property of a bias or a
  LayerNorm weight tells it apart from a weight matrix. (Hint: `parameter.ndim`.)
- `lr_factor` is two straight lines. Draw them for warmup 10 and total 100.

## Step 3: `train` without checkpoints (tests `overfit`, `accumulation`, `steps`, `early`)
- `DataLoader(..., collate_fn=...)`. Pass `functools.partial(collate, pad_id=pad_id)`.
- Shuffle with a `torch.Generator` seeded with `config.seed + epoch`, so the order of an epoch can
  be rebuilt later.
- `torch.optim.lr_scheduler.LambdaLR` takes `lr_factor`. Step it after each optimizer step.
- **Accumulation:** call `backward()` on several batches before one `step()`. What must you divide
  the loss by so that two batches of 4 equal one batch of 8?
- **Clipping:** `torch.nn.utils.clip_grad_norm_` goes between `backward` and `step`.
- **Validation:** `model.eval()`, `torch.no_grad()`, collect `sigmoid(logits)` and labels, then
  `sklearn.metrics.average_precision_score`. Switch back with `model.train()`.
- **Early stopping:** remember the best PR-AUC and count epochs that did not beat it.

## Step 4: mixed precision and checkpoints (tests `checkpoint`, `resume`)
- Use `torch.amp.autocast("cuda", ...)` and `torch.amp.GradScaler("cuda", enabled=...)`, enabled
  only if `config.amp and torch.cuda.is_available()`. With a scaler the order is:
  `scale(loss).backward()`, then `unscale_`, clip, `scaler.step`, `scaler.update`.
- Resuming is the hard part. List everything that changes during training. If any of it is missing
  from the checkpoint, the resume test fails. Think about: position within the epoch, the random
  state used by dropout, and the early-stopping counters.
- To skip finished batches, rebuild the same epoch order and ignore the first ones.

## Rules
Do not change the tests. If you think one is wrong, tell me why.
