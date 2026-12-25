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
- **A comment silences the stock model**, 10 times out of 10.
- **Valid output was being thrown away.** The decoding grammar allows a raw line break inside a
  string and strict JSON does not, so a reply with a correct fix counted as nothing.
- **The same input gave different answers**, because the random delimiter is part of the prompt.
  Evaluations now use a fixed delimiter per sample.
- **A missing dependency would have broken every real run** while all tests passed, because the
  development machine has every library. A test now hides the training-only ones.
- **A flood of output could hang the sandbox**: the Docker daemon blocked while the client had
  stopped reading. The client is now stopped before the container is killed.

## Results
TBD. Nothing has been trained yet.

## Next
Train the detector, fine-tune the model, run the four-system benchmark, then write what the
numbers say, including where PRGuard loses.
