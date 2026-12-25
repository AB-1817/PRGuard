# Progress

## Current phase
Phase 1. Waiting on Gate 0 (public repo) for CI and the real-runner measurement.

## Done
- Phase 0: scaffold, schemas, tests, CI workflow, limits, licences, architecture.
- Phase 1 steps 1-4: diff parser, placeholder detector, stock LLM with JSON schema, CLI.
- Phase 1 step 5, written but never run: `action.yml`, `templates/review.yml`.

## Next
1. After Gate 0: confirm CI is green.
2. After Gate 1: record runner time, memory and tokens/s; apply the fallback if over 10 minutes.
3. Phase 2 (does not depend on the gates).

## Open problems
- Stock model on two planted off-by-one bugs (one local run, not an evaluation): for one, the fix
  was right but the explanation and line were wrong; for the other, the fix was wrong. Both were
  labelled with an unhelpful type.
- The Linux llama.cpp wheel has not been run on a GitHub runner.
- Project licence not chosen.
