# Model cards (drafts; nothing is published)

## PRGuard bug detector
- **Base:** microsoft/unixcoder-base (Apache-2.0), one linear output.
- **Input:** one Python function, at most 512 tokens.
- **Output:** a score used to rank functions. Not a calibrated probability.
- **Data:** see `DATASET_CARD.md`.
- **Metrics** (never-seen test data, mean of 3 seeds; pair accuracy is how often a buggy function scores
  above its fix, chance is 0.50): injected bugs 0.896, real mined bugs 0.475, BugsInPy 0.432. The
  published weights are the seed 13 run. **It does not find real bugs.**
- **Limitations:** Python only; trained on functions shorter than typical real ones; labels
  partly wrong; does not see the diff; almost blind to missing code, such as a missing `None` check.
- **Files:** full-precision ONNX. An int8 version was tried and rejected because it ruined the scores.
- **Licence:** Apache-2.0.

## PRGuard review model
- **Base:** Qwen/Qwen2.5-Coder-1.5B-Instruct (Apache-2.0), LoRA adapter merged, GGUF.
- **Task:** review one function and return a JSON finding with a corrected function.
- **Data:** see `DATASET_CARD.md`. Explanations come from templates and commit messages;
  severity is set by rule.
- **Metrics:** TBD, to be measured on the quantized files.
- **Limitations:** can be talked out of reporting by comments in the code; trained without
  retrieved context; fixes must be tested.
- **Licence:** Apache-2.0. The training data holds no AGPL, GPL, LGPL or unknown-licence code.
