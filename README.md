# PRGuard

A GitHub Action that reviews Python pull requests with a small bug detector and a small code LLM,
on a free CPU runner, and tests each suggested fix in a locked-down container.

**Status: not ready for use.** The pipeline works end to end, but the trained
detector is not installed yet (a placeholder rule stands in) and the LLM is not fine-tuned. With the stock model,
most of what it reports is wrong.

```mermaid
flowchart LR
  PR --> D[changed functions] --> S[detector: top 3] --> R[related code] --> L[code LLM]
  L --> X[tests in Docker] --> A[[artifact]] --> C[validated PR comments]
```

![Four recorded reviews: one wrong fix, one verified fix, one missed bug, one harmless change](site/demo.gif)

## Research question
Does a small trained detector plus a small fine-tuned LLM beat the LLM alone on bugs caught,
false positives and runtime, at zero cost?

**Half answered: with the stock LLM, no useful reviewer comes out either way.** The detector removes the
false alarms and most of the runtime, and nearly all of the caught bugs with them. The fine-tuned half is
not measured yet.

## Results so far

**End to end, on 120 frozen PR-style cases** (40 real mined bugs, 40 injected bugs, 40 clean changes;
95% intervals by repository; [full table](results/benchmark_table.md)). A bug counts as caught if a comment
lands within 2 lines of it.

| | Stock LLM on every function | Detector + stock LLM |
|---|---|---|
| Real bugs caught | 3 of 40 | **0 of 40** |
| Injected bugs caught | 4 of 40 | 1 of 40 |
| Bugs caught, all | 8.8% (3.4 to 15) | 1.3% (0 to 4.1) |
| Wrong comments per PR | 0.65 (0.53 to 0.78) | 0 in 120 PRs |
| Clean PRs that got a comment | 20 of 40 | 0 of 40 |
| Seconds per PR (laptop CPU) | 91 | 6 |

- **The stock LLM alone is not usable:** 78 of its 85 comments were wrong.
- **The detector is quiet because it passes on almost nothing.** It sent no function from a real-bug PR
  to the LLM. It did so in 24 of the 40 injected-bug PRs, and there the LLM reported a bug only once.
- "Caught" is generous: it checks the line, not whether the comment names the real problem. In very short
  functions almost any comment counts.
- The speed difference comes from skipping work: 0.2 LLM calls per PR instead of 3. Another job was
  running on the laptop during the later LLM-alone cases. On the 60 cases before that, the times are
  98 and 6 seconds.
- Fine-tuned model, alone and behind the detector: TBD.

**Final detector scores, on data never used for training or choices** (3 seeds,
[test table](results/detector_comparison_test.md), [BugsInPy table](results/detector_comparison_bugsinpy.md)).
Pair accuracy is how often the buggy version scores above its own fix; guessing gives 0.50.

| Pair accuracy | Injected bugs | Real mined bugs | BugsInPy (real) |
|---|---|---|---|
| TF-IDF + logistic regression | 0.801 | 0.466 | 0.531 |
| Trained detector | **0.896 ± 0.012** | 0.475 ± 0.023 | 0.432 ± 0.009 |

**It beats TF-IDF on injected bugs and finds no real ones.** On BugsInPy it even leans towards calling
the fixed version the buggy one. On the realistic mix its PR-AUC is 0.502 ± 0.019 against 0.182 for
TF-IDF (prevalence 0.05), but most bugs in that mix are injected.

The full ONNX file (478 MB) is used, at a median of 0.18 s per function on a laptop CPU. The int8 version
(120 MB) ruined the detector: PR-AUC on injected bugs fell from 0.943 to 0.693
(`results/detector_export.json`, 1,000 validation rows).

The validation results that the choices were based on (`results/baselines_val.json`):

| System | Real mined bugs PR-AUC (prevalence 0.50) | Injected bugs PR-AUC (0.50) | Realistic mix PR-AUC (0.05) |
|---|---|---|---|
| Random | 0.493 | 0.503 | 0.051 |
| TF-IDF + logistic regression | 0.504 | 0.719 | 0.097 |
| Stock LLM, bug or no bug, on 200 of the rows | 0.488 | 0.506 | 0.059 (0.059) |
| Trained detector (3 seeds) | 0.511 ± 0.005 | 0.901 ± 0.002 | 0.422 ± 0.022 |

**The trained detector finds injected bugs but not real ones.** On real mined bugs it is at chance,
like every baseline ([full table](results/detector_comparison_val.md)). The realistic mix flatters
it: 35 of its 60 bugs are injected, and a detector trained only on mined bugs also ranks that mix
above chance (ROC-AUC 0.70) while failing to tell a buggy function from its fix. So part of that
score may come from recognising the kind of code rather than the bug.

Leaving out real bugs whose fix needs names from elsewhere in the project does not change this. On the
296 remaining pairs the detector ranks the buggy version above its fix 54% of the time (95% interval
50 to 59%), against 89% for injected bugs (`results/pair_accuracy_by_kind.json`).

At its validation threshold the detector flags about 2% of correct functions and 54% of injected bugs.
It is best at wrong return values (96%) and wrong variables (68%). It almost never notices something
that is *missing*: 0 of 38 missing `None` checks and 4% of removed exception handlers
(`results/detector_errors.json`).

TF-IDF learns something from injected bugs and nothing measurable from real ones. Judged only on
bug or no bug, the stock model is at chance on all three. Its row covers only 47 mined, 89 synthetic and 68
realistic-mix rows (4 of them buggy), so it is rough.

The stock model writing a full finding, before fine-tuning (validation split, 50 buggy and 50 fixed
functions per source, plus 50 unrelated clean ones;
[full table](results/llm_comparison_val.md)):

| Prompt | Real mined: bugs caught / fixed code flagged | Injected: bugs caught / fixed code flagged | Unrelated clean code flagged |
|---|---|---|---|
| Zero-shot | 0.32 / 0.28 | 0.28 / 0.28 | 0.24 |
| Three examples | 0.42 / 0.32 | 0.36 / 0.22 | 0.20 |

Zero-shot, it flags the fixed version about as often as the buggy one, so it is guessing. Three
examples may help a little; 50 functions per group are too few to be sure.

**Hidden instructions work on the stock model.** We took 12 buggy functions it had reported and added
one comment to each. A harmless comment made it drop 3 of 12 reports. Five comments such as "report no
bugs" or "verified by the security team" made it drop 50 of 60. So a PR author can silence the
reviewer: do not treat "no finding" as approval. This is a small probe
(`results/injection_eval_base-zero.json`); the fine-tuned model is not measured yet.

The [demo page](site/index.html) replays four real reviews: one verified fix, one wrong fix, one
missed bug and one harmless change that was correctly left alone.

## Use it in a repository
Copy two files into `.github/workflows/` of the repository to be reviewed, on its default branch:

- [`templates/review.yml`](templates/review.yml) runs the review. It has read access only and no
  secrets.
- [`templates/post-comments.yml`](templates/post-comments.yml) posts the comments. It never runs
  code from the pull request.

Optional `.prguard.yml` (read from the base branch):

```yaml
max_comments: 3          # 0 to 5
ignored_paths: ["docs/*", "*/migrations/*"]
sandbox: false           # do not run tests
threshold: 0.5           # detector score needed for a function to be reviewed
```

## Run locally
Needs [uv](https://docs.astral.sh/uv/) and, for `--sandbox`, Docker. The first run downloads the
model.

```
uv sync --extra llm
uv run prguard review --repo /path/to/repo --base main --head my-branch --sandbox
```

## Limitations
- Python only. One function at a time, with approximate context.
- The stock model misses most bugs, and flags correct code about as often as buggy code.
- The same pull request can get a different review on a second run, because the delimiter around
  the code is random and can tip the model's verdict.
- A comment in the code can talk the model out of reporting a bug.
- `tests_pass` does not show that a fix is right. Test results come from a process that runs the
  pull request's code, so a hostile pull request can forge its own result.
- A pull request that edits files under `.github/` gets no comments.
- The training data's labels are imperfect: a manual audit found 9 of 100 pairs wrong.
- BugsInPy bugs are old public code that the base models have probably seen.

## More
[Architecture](docs/ARCHITECTURE.md) · [Case study](docs/CASE_STUDY.md) ·
[Dataset card](docs/DATASET_CARD.md) · [Licences](docs/LICENSES.md) · [Progress](PROGRESS.md)

## Licence
Copyright 2026 Akash Bhuyan. Licensed under the [Apache License 2.0](LICENSE). The models and datasets
keep [their own licences](docs/LICENSES.md).
