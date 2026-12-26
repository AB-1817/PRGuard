# Case study (in progress)

## Problem
Automated review tools are mostly paid services running large models. Can a 1.5B model on a free
CPU runner do something useful, and does a small detector in front of it help?

## Decisions
- **Detector before the LLM.** The LLM takes tens of seconds per function on CPU, so something
  cheap has to choose which functions it sees.
- **Whole function, not a diff, from the model.** Small models number diff lines badly.
- **Two workflows.** The job that runs pull request code cannot write; the job that writes never
  runs that code.
- **Tests decide what a fix is called.** Only a test that goes from failing to passing earns
  `verified`.

## What failed or surprised
- **The first dataset had the wrong shape.** CommitPackFT files are at most 97 lines, so training
  functions were much shorter than real ones. Switched to mining full CommitPack. A gap remains.
- **TF-IDF is at chance on real bugs** on validation data, while it does learn injected ones. So
  injected bugs are an easier and different problem, and results must stay separate.
- **One prompt change cut the bugs caught from 0.88 to 0.32** (real mined bugs, stock model,
  validation). Listing the JSON schema in the prompt made it report far less, and it flagged fixed
  code less as well: 0.76 before, 0.28 after. Both versions flag fixed code nearly as often as buggy
  code. The earlier numbers are in the git history of `results/llm/base-zero_val.json`.
- **A 0% with two causes.** Without constrained decoding no reply was usable. The prompt did not
  name two required fields. That is fixed, but the model also wraps every reply in a Markdown code
  fence. Ignoring the fence, 41 to 58% of replies now follow the schema.
- **The first prompt injection probe proved little.** It had no control, and the random delimiter
  could change a verdict by itself. The new one compares against a harmless comment.
  Hidden instructions made the stock model drop 50 of 60 reports, the harmless comment 3 of 12.
- **Valid output was being thrown away.** The decoding grammar allows a raw line break inside a
  string and strict JSON does not, so a reply with a correct fix counted as nothing.
- **The same input gave different answers**, because the random delimiter is part of the prompt.
  Evaluations now use a fixed delimiter per sample.
- **A missing dependency would have broken every real run** while all tests passed, because the
  development machine has every library. A test now hides the training-only ones.
- **Shrinking the detector broke it.** int8 quantization cut the file from 478 to 120 MB, but moved
  scores by up to 0.82 and no function passed the threshold any more. Three gentler variants failed
  the same way. The full file is shipped (`results/detector_export.json`).
- **A flood of output could hang the sandbox**: the Docker daemon blocked while the client had
  stopped reading. The client is now stopped before the container is killed.

## Results
Stock-model baselines are in `results/llm_comparison_val.md`. Trained detector on
validation data: PR-AUC 0.901 on injected bugs and 0.511, which is chance, on real ones
(`results/detector_comparison_val.md`). Bugs that look visible in the function alone are not clearly
better: 54% of pairs ranked correctly, 95% interval 50 to 59%. The final test
says the same: the buggy version scores above its fix in 90% of injected pairs, 47% of real mined pairs
and 43% of BugsInPy pairs (`results/detector_comparison_test.md`, `..._bugsinpy.md`).

End to end on 120 frozen cases (`results/benchmark_table.md`), the stock model alone caught 7 of 80 bugs
and made 78 wrong comments. With the detector in front it caught 1 and made none, in 6 seconds per pull
request instead of 91. Both parts lose bugs. The detector passed on nothing from the 40 real-bug cases. It
did pass on a function in 24 of the 40 injected-bug cases, and there the model reported a bug once.
So the detector makes the tool quiet and fast, not better at finding bugs.

Fine-tuned model: TBD.

## Next
Fine-tune the model and run it on the same cases. It could help on the 24 injected-bug cases that already
reach it. It cannot help on real bugs behind this detector, which passes none of them on; that needs a
detector that sees more than one function.
