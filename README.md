# PRGuard

**An AI reviewer for Python pull requests that runs on GitHub's free CPU runners: no API key, no server, no cost.**

[![CI](https://github.com/AB-1817/PRGuard/actions/workflows/ci.yml/badge.svg)](https://github.com/AB-1817/PRGuard/actions/workflows/ci.yml)
[![Licence: Apache 2.0](https://img.shields.io/badge/licence-Apache_2.0-blue.svg)](LICENSE)
![Python 3.11](https://img.shields.io/badge/python-3.11-blue.svg)

A small bug detector picks the riskiest changed functions, a small code LLM explains the problem and
writes a fix, and a locked-down Docker container runs your tests on that fix before anything is posted.

![Four recorded reviews: one wrong fix, one verified fix, one missed bug, one harmless change](site/demo.gif)

*Recorded results from real runs, including a wrong fix and a missed bug.*

> **Status: research project, not ready for production.** Everything runs end to end, all four systems
> are measured below, and the trained detector (`AB1817/prguard-detector`) and fine-tuned LLM
> (`AB1817/prguard-reviewer`) are published and pinned in the Action.

## The question

Does a small trained detector plus a small fine-tuned LLM beat the LLM alone on bugs caught, false
alarms and runtime, at zero cost?

**Answer so far:** on **injected** bugs, yes — detector + fine-tuned LLM catches 20 of 40 with only
1 wrong comment in 120 pull requests, about 12× faster than the stock LLM alone. On **real mined**
bugs, no: the detector forwards none of them, and even without the detector the fine-tuned LLM
catches the same 3 of 40 as the stock model (with fewer wrong comments).

| 120 pull-request-style cases | Stock LLM alone | Detector + stock LLM | Fine-tuned LLM alone | Detector + fine-tuned LLM |
|---|---|---|---|---|
| Real bugs caught | 3 of 40 | 0 of 40 | 3 of 40 | 0 of 40 |
| Injected bugs caught | 4 of 40 | 1 of 40 | 25 of 40 | **20 of 40** |
| Wrong comments | 78 | 0 | 35 | **1** |
| Clean pull requests that got a comment | 20 of 40 | 0 of 40 | 11 of 40 | **0 of 40** |
| Seconds per pull request (first 60 undisturbed) | 97.5 | 6.0 | 64.7 | **7.6** |

The detector learned injected bugs well, but that did not carry over to real ones:

| How often the buggy version scores above its fix (guessing: 0.50) | Injected bugs | Real mined bugs | BugsInPy |
|---|---|---|---|
| TF-IDF + logistic regression | 0.801 | 0.466 | 0.531 |
| Trained detector, 3 seeds | **0.896 ± 0.012** | 0.475 ± 0.023 | 0.432 ± 0.009 |

**What this shows:** a detector tested only on injected bugs would have looked like a success. Real and
injected bugs are therefore always reported separately here.

Intervals, validation tables, bug types and caveats are in **[Results in detail](docs/RESULTS.md)**.

## How it works

![PRGuard Architecture](site/architecture.svg)

| Part | What it uses |
|---|---|
| Changed functions | tree-sitter |
| Bug detector | UniXcoder with one output, trained in plain PyTorch, exported to ONNX |
| Related code | an in-memory call graph within a token budget |
| Code LLM | Qwen2.5-Coder-1.5B, 4-bit, llama.cpp, output forced into a JSON schema |
| Fine-tuning | QLoRA (1 epoch, rank 16, 17,476 examples, `val_loss` 0.0958) |
| Training data | 36,881 functions, split by repository, with near duplicates removed |

Each suggested fix gets one exact status:

| Status | Meaning |
|---|---|
| `verified` | a test that failed before now passes, and nothing else broke |
| `tests_pass` | all tests pass, but they also passed before, so the fix is **not** proven |
| `failed` | the fix breaks a test or does not apply |
| `untested` | the tests could not judge it; the reason is shown |

## Live runs

Tested on [`AB-1817/prguard-playground`](https://github.com/AB-1817/prguard-playground) using the published
detector and fine-tuned reviewer on GitHub's free CPU runners (no API key, no secrets):

- **Same-repo PR — [`prguard-playground#2`](https://github.com/AB-1817/prguard-playground/pull/2):**
  caught `wrong_return_value` in `add()` (`return None` → `return a + b`), `status: verified`
  (`1 failing test(s) now pass`), detector score `1.00`, posted inline by `github-actions` Bot.
- **Fork PR — [`prguard-playground#3`](https://github.com/AB-1817/prguard-playground/pull/3):**
  from an external fork (`akashb1804-arch:fork-test`), both workflows ran safely and posted a summary
  comment in 33 s — **missed** the subtle `>` vs `<` boundary bug in `apply_discount()` (`Reviewed 0 of 3 changed functions`; detector filtered it out), matching the limitation reported above.

## Add it to your repository

No secrets or extra accounts needed.

1. Copy [`templates/review.yml`](templates/review.yml) to `.github/workflows/prguard.yml`.
2. Copy [`templates/post-comments.yml`](templates/post-comments.yml) to
   `.github/workflows/prguard-comments.yml`.
3. Commit both to your default branch and open a pull request that changes a Python file.

A failed or slow review never blocks a merge. To change the defaults, add `.prguard.yml` to your default
branch:

```yaml
max_comments: 3          # 0 to 5
ignored_paths: ["docs/*", "*/migrations/*"]
sandbox: false           # do not run tests
threshold: 0.5           # detector score needed for a function to be reviewed
```

## Try it locally

Needs [uv](https://docs.astral.sh/uv/), and Docker for `--sandbox`. The first run downloads the
LLM.

```
git clone https://github.com/AB-1817/PRGuard.git
cd PRGuard
uv sync --extra llm
uv run prguard review --repo /path/to/repo --base main --head my-branch --sandbox
```

## Security

Pull requests are untrusted code, so the design assumes they are hostile.

- **Two separate jobs.** The one that runs pull request code cannot write anything. The one that posts
  comments never runs that code, and checks the result file against the GitHub API first.
- **Locked-down tests.** No network, no root, no capabilities, a read-only file system, and limits on memory,
  CPU, processes, time and output. [Security tests](tests/security) attack these limits.
- **Harmless comments.** Text from the model cannot mention people, add links or inject HTML.
- **Never merges or pushes.** It only comments.

## Limitations

- **"No finding" does not mean the code is fine.** It misses most real bugs, and a comment hidden in the code
  can silence it: such comments made the stock LLM drop 50 of 60 reports (vs. 3 of 12 harmless control).
  Fine-tuning with steering comments cut that to 11 of 60 (vs. 1 of 12 harmless), though fake chat tokens
  still silenced 8 of 12 reports.
- **Most comments from the stock LLM alone are wrong:** 78 of 85 in the comparison above (35 of 63 for
  the fine-tuned LLM alone, and 1 of 21 behind the detector).
- Python only, one function at a time, with approximate context.
- The same pull request can get a different review on a second run.
- A hostile pull request can forge its own test result, because its code runs in the test process.
- Pull requests that edit files under `.github/` get no comments.
- The training labels are imperfect: a manual audit found 9 of 100 pairs wrong.
- The base models have probably seen the BugsInPy bugs, which are old public code.

## Reproduce the numbers

```
uv sync --extra data
make reproduce    # rebuilds every results table from the saved result files
make check        # format, lint, types, tests and a small quality gate
```

Seeds are fixed, models are pinned by commit, and every use of the test data is logged in
[`results/test_access.log`](results/test_access.log).

## Documentation

| | |
|---|---|
| [Results in detail](docs/RESULTS.md) | every table, with intervals and caveats |
| [Case study](docs/CASE_STUDY.md) | decisions, and what failed |
| [Architecture](docs/ARCHITECTURE.md) | modules, sandbox and security design |
| [Dataset card](docs/DATASET_CARD.md) | sources, filters, counts and known problems |
| [Model cards](docs/MODEL_CARDS.md) | published models on Hugging Face, with metrics and caveats |
| [Decisions](DECISIONS.md) and [progress](PROGRESS.md) | why things are the way they are, and what is next |

## Licence

Copyright 2026 Akash Bhuyan. Licensed under the [Apache License 2.0](LICENSE). The models and datasets
keep [their own licences](docs/LICENSES.md).
