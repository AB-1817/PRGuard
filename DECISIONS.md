# Decisions

| Decision | Alternatives | Reason |
|---|---|---|
| Kaggle primary, Colab backup | Colab primary | Chosen by the owner; stated weekly quota |
| uv with `uv.lock` | pip-tools | Already installed; one lock file for CI and the Action |
| llama-cpp-python 0.3.36 wheel | 0.3.38; llama.cpp binaries; build from source | 0.3.38 crashed with an illegal instruction on the laptop; 0.3.36 runs with AVX2 |
| Official Qwen GGUF, pinned revision | Third-party GGUF | From the model's authors |
| tree-sitter for function extraction | stdlib `ast` | Still extracts functions from files with syntax errors; needed for retrieval later |
| Changed = the function's own text differs from the base version | Map diff hunks to line ranges | Deletions, moves and nested functions are handled without special cases |
| Config defaults in code, file only when passed | Read config from the working directory | The working directory is the untrusted PR checkout |
| Fix commits picked by subject-line keywords | Whole message; an LLM filter | Cheap and reproducible; the audit measures the error |
| Deduplicate whole pairs, before splitting | Deduplicate within splits | No near duplicate can cross splits |
| Realistic prevalence 5% | Another value | An assumption; no measured rate for real PRs |
| Shortcut limit ROC-AUC 0.6 | 0.5 exactly | Judgement call for "clearly beats chance" |
| Training code is dedented | Keep original indentation | Methods and functions look alike; inference must dedent too |
| Truncation window centres on PR-changed lines for buggy and clean alike | Window only on known bug lines | Otherwise the window position reveals the label |
| Mean pooling over real tokens | First-token pooling | Simple and unaffected by padding |
| Baseline thresholds come from realistic validation data | 0.5 | Matches the specification; few positives, so it is noisy |
| Owner asked for the training loop to be written for them; `tests/learn` now runs by default | Owner writes it | Owner's choice; explained in `docs/learn/TRAIN_EXPLAINED.md`. It applies to this part only |
| `ReviewedFinding` wrapper | Add fields to `Finding` | `Finding` stays exactly what the LLM produces |
| Mine CommitPack shards 1-4, filtering while streaming | Keep CommitPackFT | Its files are at most 97 lines, so functions were far shorter than real ones |
| Gate 2 passes on the owner's audit (9 of 100 wrong) | Tighten the filters and rebuild | Under the 25% limit; the AI screen's less certain result is reported beside it |

## Copyleft and unknown-licence code left out of the dataset
Repositories under AGPL, GPL, LGPL or an unknown licence are excluded. The alternative was to
keep them and document the risk. A model trained on the data will be published, so the simpler
position was chosen. Cost: 5,123 records dropped; the dataset went from 38,515 to 36,881 samples.
