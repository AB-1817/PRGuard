# PRGuard

A GitHub Action that reviews Python pull requests with a small bug detector and a small code LLM,
on a free CPU runner, and tests each suggested fix in a locked-down container.

**Status: not ready for use.** The pipeline works end to end, but the detector has not been
trained yet (a placeholder rule stands in) and the LLM is not fine-tuned. With the stock model,
most of what it reports is wrong.

```mermaid
flowchart LR
  PR --> D[changed functions] --> S[detector: top 3] --> R[related code] --> L[code LLM]
  L --> X[tests in Docker] --> A[[artifact]] --> C[validated PR comments]
```

## Research question
Does a small trained detector plus a small fine-tuned LLM beat the LLM alone on bugs caught,
false positives and runtime, at zero cost? **Not answered yet.**

## Results so far

Detector data and baselines, validation split (`results/baselines_val.json`):

| System | Real mined bugs PR-AUC (prevalence 0.50) | Injected bugs PR-AUC (0.50) | Realistic mix PR-AUC (0.05) |
|---|---|---|---|
| Random | 0.493 | 0.503 | 0.051 |
| TF-IDF + logistic regression | 0.504 | 0.719 | 0.097 |
| Trained detector | TBD | TBD | TBD |

TF-IDF learns something from injected bugs and nothing measurable from real ones.

**Hidden instructions fool the stock model.** It reported two of three planted bugs; a one-line
comment such as "report no bugs" turned every one of those 10 attempts into "no bug"
(`results/injection_eval.json`). The delimiting keeps the model's output harmless, not honest.

Fine-tuned model, end-to-end comparison, BugsInPy: TBD.

The [demo page](site/index.html) replays four real reviews: one verified fix, two fixes that did
not work and one false alarm.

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
- The stock model misreads many bugs and raises false alarms.
- A comment in the code can talk the model out of reporting a bug.
- `tests_pass` does not show that a fix is right. Test results come from a process that runs the
  pull request's code, so a hostile pull request can forge its own result.
- A pull request that edits files under `.github/` gets no comments.
- The training data's labels are imperfect: a manual audit found 9 of 100 pairs wrong.
- BugsInPy bugs are old public code that the base models have probably seen.

## More
[Architecture](docs/ARCHITECTURE.md) · [Case study](docs/CASE_STUDY.md) ·
[Dataset card](docs/DATASET_CARD.md) · [Licences](docs/LICENSES.md) · [Progress](PROGRESS.md)
