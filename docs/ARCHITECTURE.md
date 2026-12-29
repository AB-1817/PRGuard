# Architecture

```mermaid
flowchart TD
  PR[PR opened or updated] --> D[Diff: changed Python functions]
  D --> S[Detector scores each function]
  S --> T[Top 3 above threshold]
  T --> R[Retrieve related code]
  R --> L[LLM: JSON finding and fixed function]
  L --> X[Docker sandbox runs tests]
  subgraph review.yml - read-only, no secrets
    D
    S
    T
    R
    L
    X
  end
  X --> A[[ReviewResult artifact - untrusted]]
  A --> P[post-comments.yml: validate, then comment]
```

All stages are built. The detector is still a placeholder and the LLM is the stock model.

## Modules

| Path | Does |
|---|---|
| `diff/` | changed functions between two commits (tree-sitter); skips generated files |
| `detector/` | data, training loop, ONNX export, runtime detector |
| `retrieval/` | call graph and context within a token budget, whole items only |
| `llm/` | prompts, llama.cpp inference, training data, scoring |
| `sandbox/` | apply the fix, build the image, run tests, name the status |
| `github/` | comment texts, validation and posting, job summary |
| `benchmark/` | PR-style cases and paired comparison |

## The sandbox

| Stage | Network | What runs |
|---|---|---|
| Build | yes, no secrets | `pip install` of the repository's requirements, in `docker build` |
| Test | none | pytest on a copy of the files, as an unprivileged user |

The test stage drops all capabilities, forbids new privileges, has a read-only root with one
size-limited tmpfs, limits memory, CPU, processes, time and output, and mounts the workspace
read-only. `tests/security/test_sandbox.py` attacks each of these.

Status rules: `verified` needs a test that failed before and passes after, with nothing newly
broken. `tests_pass` means everything passed both times. `failed` means a passing test broke or
the fix did not apply. Anything else is `untested`, including a fix that leaves a failing test
failing; the reason is shown with the status.

## Security design changes to the original specification

1. **Fork PRs.** Reports say `workflow_run.pull_requests` is empty for forks
   (https://github.com/github/docs/issues/22501). The posting job therefore takes the PR number
   from the artifact and accepts it only if the API shows that PR is open, targets this
   repository, and has the same head commit and head repository as the triggering run.
2. **Forged results.** A `pull_request` run uses the workflow files from the PR, so a PR can upload
   any artifact, including a false `verified`. Schema checks cannot detect this. The posting job
   refuses PRs that touch `.github/`, and the remaining risk is listed as a limitation.
3. **Config.** `action.yml` passes PRGuard's own file. A repository's `.prguard.yml` is read
   from the base commit and may only change the threshold, comment count, ignored paths and
   whether the sandbox runs.

## Evaluation caveats

- BugsInPy bugs are old public code that the pretrained models have probably seen. Report this,
  and consider a small set of fixes newer than the models.
- BugsInPy has no licence file, so its code is never committed.

## Schema additions

`ReviewedFinding` ties a `Finding` to a file, function, line range, detector score (used to rank
comments) and verification status. `Finding.line` is relative to the function.

## Compute budget

| Work | Where | Cost so far |
|---|---|---|
| Review of 2 small functions, stock Q4_K_M, i5-12500H laptop, 4 threads | Laptop | one run: 59 s total (20 s model load, 38 s LLM), 1.9 GB peak |
| Review of 1 small function, same model | Actions runner | one run: 17.65 s total (10.81 s load, 6.83 s LLM), 2.1 GB peak (`results/phase1_runner.json`) |
| Data mining and dedup | Kaggle CPU | Not recorded |
| Detector training | Kaggle / Colab GPU | ~1 h per run (3 final runs) |
| QLoRA training | Kaggle GPU (T4) | 5.26 h (18,945 s), peak 5.26 GB VRAM (`results/llm_training.json`) |

## Risk register

| Risk | Effect | Response |
|---|---|---|
| CPU inference too slow | Misses the 10-minute target | Fewer functions, shorter output, shorter context |
| Stock LLM is weak | Wrong findings | Expected baseline; fine-tune, report honestly |
| Too few mined bug fixes | Weak training set | Fall back to full CommitPack or mine repositories |
| Prebuilt llama.cpp wheel needs unsupported CPU features | Crash (seen with 0.3.38 on Windows) | Pinned 0.3.36; verify on the runner |
| Data leakage | False results | Repo-group splits, near-duplicate removal, automated tests |
| Kaggle quota or hardware changes | Delayed training | Resumable checkpoints; Colab backup |
| Little laptop disk (21 GB free on E:) | Cannot hold data | Keep data and checkpoints off the laptop |
| Six-week schedule | Incomplete scope | Cut list in the specification |
