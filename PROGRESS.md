# Progress

## Current phase
Phases 0 and 1 done (Gates 0 and 1 passed, CI green). Phase 2 built, waiting on the audit (Gate 2).

## Done
- Phase 0: scaffold, schemas, tests, CI workflow, limits, licences, architecture.
- Phase 1 steps 1-4: diff parser, placeholder detector, stock LLM with JSON schema, CLI.
- Phase 1 steps 5-6: the Action reviewed a real PR in `AB-1817/prguard-playground`. Timing is in
  `results/phase1_runner.json`, far inside the 10-minute limit, so no fallback was needed.
- Phase 2: dataset built (`docs/DATASET_CARD.md`), leakage tests pass, rebuild gave the same
  report. The test split has only been read by the build and leakage checks, not to evaluate.

## Next
1. After Gate 2: tighten filters if more than about 25% of mined labels are wrong.
2. Phase 3: baselines, dataset and collate code, then the training loop interface and tests
   for the owner to implement (Gate 3a).

## Open problems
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
