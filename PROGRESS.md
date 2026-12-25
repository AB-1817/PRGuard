# Progress

## Current phase
Phase 3. Training loop written and tested on CPU. Waiting on a data decision.

## Done
- Phase 0: scaffold, schemas, tests, CI workflow, limits, licences, architecture.
- Phase 1 steps 1-4: diff parser, placeholder detector, stock LLM with JSON schema, CLI.
- Phase 1 steps 5-6: the Action reviewed a real PR in `AB-1817/prguard-playground`. Timing is in
  `results/phase1_runner.json`, far inside the 10-minute limit, so no fallback was needed.
- Phase 2: dataset built (`docs/DATASET_CARD.md`), leakage tests pass, rebuild gave the same
  report. The test split has only been read by the build and leakage checks, not to evaluate.

- Phase 3 so far: model, losses, truncation, metrics, BugsInPy test set
  (`results/bugsinpy_report.json`), baselines on validation (`results/baselines_val.json`), and
  the training-loop exercise (`docs/learn/TRAINING_LOOP.md`).

## Next
1. Decide the data source (see the first open problem). Rebuild and rerun baselines if changed.
2. Audit 100 labels (Gate 2) on the final data.
3. Gate 3a: closed; the loop was written at the owner's request.
4. Then: training script, experiments, MLflow, Kaggle launcher with a 200-sample smoke test,
   evaluation, ONNX export. `requirements-train.txt` is written with the smoke test.
5. Stock LLM zero-shot baseline: script ready (`--llm`), not run.

## Open problems
- **Training functions are far shorter than real ones.** CommitPackFT files are at most 97 lines.
  Median function length is 7 lines in train and 26 in BugsInPy, and 30% of BugsInPy functions
  exceed the 512-token limit (`results/length_gap.json`). No training function does, so the
  head-versus-window truncation comparison cannot be run on this data. Proposed: mine full
  CommitPack Python shards instead.
- TF-IDF on real mined bugs (validation) is at chance: PR-AUC 0.511 at prevalence 0.5.
- BugsInPy: 440 of 501 bugs gave samples.
- Stock model on two planted off-by-one bugs (one local run, not an evaluation): for one, the fix
  was right but the explanation and line were wrong; for the other, the fix was wrong. Both were
  labelled with an unhelpful type.
- Realistic val and test subsets have few buggy functions (27 and 32), so intervals will be wide.
- Very few synthetic `mutable_default_argument` (5) and `off_by_one` (78) samples.
- The inference pipeline must dedent functions before the trained detector sees them.
- Runner review of one planted bug: correct fix, but wrong explanation, wrong line (3, not 4),
  type `other` and severity low.
- The job summary puts the explanation in a code block that does not wrap, so it is hard to read.
- Project licence not chosen. Hugging Face username not given.
