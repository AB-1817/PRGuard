# Model cards (drafts; nothing is published)

## PRGuard bug detector
- **Base:** microsoft/unixcoder-base (Apache-2.0), one linear output.
- **Input:** one Python function, at most 512 tokens.
- **Output:** a score used to rank functions. Not a calibrated probability.
- **Data:** see `DATASET_CARD.md`.
- **Metrics:** TBD.
- **Limitations:** Python only; trained on functions shorter than typical real ones; labels
  partly wrong; does not see the diff.
- **Licence:** TBD.

## PRGuard review model
- **Base:** Qwen/Qwen2.5-Coder-1.5B-Instruct (Apache-2.0), LoRA adapter merged, GGUF.
- **Task:** review one function and return a JSON finding with a corrected function.
- **Data:** see `DATASET_CARD.md`. Explanations come from templates and commit messages;
  severity is set by rule.
- **Metrics:** TBD, to be measured on the quantized files.
- **Limitations:** can be talked out of reporting by comments in the code; trained without
  retrieved context; fixes must be tested.
- **Licence:** TBD. The training data holds no AGPL, GPL, LGPL or unknown-licence code.
