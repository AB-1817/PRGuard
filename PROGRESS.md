# Progress

## Current phase
Phase 2 built, waiting on the audit (Gate 2). Phase 1 waiting on the public repo (Gates 0 and 1).

## Done
- Phase 0: scaffold, schemas, tests, CI workflow, limits, licences, architecture.
- Phase 1 steps 1-4: diff parser, placeholder detector, stock LLM with JSON schema, CLI.
- Phase 1 step 5, written but never run: `action.yml`, `templates/review.yml`.
- Phase 2: dataset built (`docs/DATASET_CARD.md`), leakage tests pass, rebuild gave the same
  report. The test split has only been read by the build and leakage checks, not to evaluate.

## Next
1. After Gate 0: confirm CI is green.
2. After Gate 1: record runner time, memory and tokens/s; apply the fallback if over 10 minutes.
3. After Gate 2: tighten filters if more than about 25% of mined labels are wrong.
4. Phase 3: baselines, dataset and collate code, then the training loop interface and tests
   for the owner to implement (Gate 3a).

## Open problems
- Stock model on two planted off-by-one bugs (one local run, not an evaluation): for one, the fix
  was right but the explanation and line were wrong; for the other, the fix was wrong. Both were
  labelled with an unhelpful type.
- Realistic val and test subsets have few buggy functions (27 and 32), so intervals will be wide.
- Very few synthetic `mutable_default_argument` (5) and `off_by_one` (78) samples.
- The inference pipeline must dedent functions before the trained detector sees them.
- The Linux llama.cpp wheel has not been run on a GitHub runner.
- Project licence not chosen.
