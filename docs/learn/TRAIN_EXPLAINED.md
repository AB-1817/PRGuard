# `train.py` explained

File: `src/prguard/detector/train.py`. Tests: `tests/learn/test_train.py`.

## The idea
Show the model a few functions, measure how wrong it was, nudge its weights, repeat.

## Data
- `FunctionDataset` stores the examples and hands them out by position.
- `collate` turns a few examples into rectangles of numbers. Short functions are padded to the
  longest one **in that batch**. The mask is 1 for real tokens and 0 for padding, so the model
  ignores the padding.

## Optimizer and learning rate
- `build_optimizer` makes two groups. Weight decay shrinks weights a little on each step to limit
  overfitting. It is applied to matrices (`ndim > 1`), not to biases or LayerNorm weights.
- `lr_factor` scales the learning rate: it climbs from 0 to 1 during warmup, then falls to 0.
  Large early steps could damage the pretrained encoder. The first step has factor 0.

## Helpers
- `_loader` wraps the data in a `DataLoader` with batches we choose ourselves. Its private random
  generator leaves the global random state alone.
- `_split` cuts a list of positions into batches.
- `_logits` runs the model. On a GPU, `autocast` does the heavy arithmetic in 16-bit.
- `_validate` scores the validation set with dropout off (`model.eval()`) and no gradients, and
  returns PR-AUC.
- `_save` writes a temporary file and renames it, so a crash cannot leave half a checkpoint.

## `train`, from top to bottom
1. **Count the steps.** One optimizer step uses `accumulation_steps` batches. The schedule needs
   the total.
2. **Create the tools:** optimizer, scheduler, and the gradient scaler (does nothing on a CPU).
3. **Resume, if asked.** Load weights, optimizer, scheduler, scaler, history, position and random
   state.
4. **For each epoch,** shuffle with `seed + epoch`. The same order can then be rebuilt after a
   restart, and the `done` batches skipped.
5. **For each step:**
   - `zero_grad`: clear old gradients.
   - For each batch: forward pass, loss, `backward`. Dividing the loss by `count` makes two
     batches of 4 equal one batch of 8. Scaling stops tiny 16-bit gradients becoming zero.
   - `unscale_`, then clip: limit the size of the gradient so one odd batch cannot wreck the model.
   - `scaler.step` changes the weights; `scheduler.step` moves the learning rate.
6. **After each epoch,** validate. A new best score saves `best.pt`. After `patience` epochs
   without one, stop.
7. **Save `last.pt`** to resume from.

`train` leaves the model with the **last** weights. To evaluate, load `best.pt`.

## Limits
- Tested on a CPU with a tiny model. The mixed-precision GPU path has not run yet; the Kaggle
  smoke test is its first real check.
- `last.pt` is saved at the end of each epoch (and at a requested stop), so a killed session
  loses the unfinished epoch.

## Check that you understand it
1. Why is padding done per batch and not to 512?
2. What breaks if `zero_grad` is removed?
3. Why is the loss divided by `count`?
4. Why does the checkpoint hold the random state?
5. Why is early stopping based on PR-AUC and not on training loss?
