# Progress

## Current phase
Phase 3. Dataset rebuilt from CommitPack and training loop written. Label audit done (Gate 2).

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
1. Data source decided; dataset rebuilt, leakage tests pass, baselines rerun.
2. Gate 2 done. AGPL, GPL, LGPL and unknown-licence repositories removed; dataset rebuilt.
3. Gate 3a: closed; the loop was written at the owner's request.
4. Then: training script, experiments, MLflow, Kaggle launcher with a 200-sample smoke test,
   evaluation, ONNX export. `requirements-train.txt` is written with the smoke test.
5. Stock LLM zero-shot baseline: script ready (`--llm`), not run.

## Open problems
- Training functions are still shorter than real ones: median 12 lines and 134 tokens, against 26
  and 266.5 in BugsInPy; 11% against 30% exceed 512 tokens (`results/length_gap.json`). The
  head-versus-window truncation comparison can now be run.
- TF-IDF on real mined bugs (validation) is at chance: PR-AUC 0.504 at prevalence 0.5.
- TF-IDF on the realistic validation subset has PR-AUC 0.097 (prevalence 0.05). It was 0.196
  before the licence filter changed the data; with about 60 bugs this figure moves a lot.
- Label noise: the owner's audit found 9 of 100 pairs wrong; a separate AI screen found 13
  wrong and 19 unclear, so the true share may be above the 25% limit.
- BugsInPy: 440 of 501 bugs gave samples.
- Stock model on two planted off-by-one bugs (one local run, not an evaluation): for one, the fix
  was right but the explanation and line were wrong; for the other, the fix was wrong. Both were
  labelled with an unhelpful type.
- Realistic val and test subsets have few buggy functions (60 and 63), so intervals will be wide.
- Very few synthetic `mutable_default_argument` samples (13 across splits).
- The inference pipeline must dedent functions before the trained detector sees them.
- Runner review of one planted bug: correct fix, but wrong explanation, wrong line (3, not 4),
  type `other` and severity low.
- The job summary puts the explanation in a code block that does not wrap, so it is hard to read.
- Project licence not chosen. Hugging Face username not given.
