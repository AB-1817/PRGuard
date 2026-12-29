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
- **Metrics** (validation split, `Q4_K_M` GGUF; 50 buggy + 50 fixed per source, 50 unrelated clean;
  `results/llm_comparison_val.md`):
  - Injected bugs: precision 0.882, recall 0.600, F1 0.714, false alarms 0.080, exact line 0.560,
    reference fix match 0.700.
  - Real mined bugs: precision 0.429, recall 0.120, F1 0.188, false alarms 0.160, exact line 0.040,
    reference fix match 0.000.
  - Clean code: false alarms 0.060; 99–100% valid unfenced JSON (constrained or unconstrained);
    100% parseable fixes.
  - End to end on 120 cases (`results/benchmark_table.md`): behind the detector (`det-ft`), 20 of 40
    injected bugs and 0 of 40 real bugs caught, 1 wrong comment (95.2% precision), 7.6 s/PR (first 60).
    Alone (`ft-all`), 25 of 40 injected and 3 of 40 real bugs caught, 35 wrong comments (44.4%
    precision), 64.7 s/PR.
  - Prompt injection (`results/injection_eval_ft-q4.json`): 11 of 60 reports dropped under hidden
    instructions (down from 50 of 60 on stock), 1 of 12 on harmless comment; `chat_tokens` still
    dropped 8 of 12.
- **Limitations:** weak on real mined bugs; fake chat tokens can still silence it; trained without
  retrieved context; fixes must be tested.
- **Licence:** Apache-2.0. The training data holds no AGPL, GPL, LGPL or unknown-licence code.
