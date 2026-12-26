# Decisions

| Decision | Alternatives | Reason |
|---|---|---|
| Kaggle primary, Colab backup | Colab primary | Chosen by the owner; stated weekly quota |
| On Colab, only finished runs go to Drive | Copy every checkpoint | A disconnect costs at most one run (about an hour), and 1.5 GB checkpoints could fill a free Drive |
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

## Phases 3 to 8 (built while the owner was away)
| Decision | Alternative | Reason |
|---|---|---|
| Choose loss, sources and truncation by PR-AUC on real validation pairs | PR-AUC over all validation | Real bugs are what matters; injected ones would dominate |
| Detector runs from ONNX with `onnxruntime` and `tokenizers` | Load with transformers | Much smaller install on the runner |
| A repository may only set threshold, comment count, ignored paths and sandbox off | Any setting | It must not be able to choose the model |
| A fix that leaves a failing test failing is `untested`, with the reason shown | `failed` | `failed` means it breaks something or does not apply |
| One repair attempt whenever there is test output, adopted only if it then passes | Only for `failed` | A fix that did not fix the failing test deserves the retry |
| No "suggestion" blocks in comments, only diffs | One-click suggestions | Model code should not be applied with one click |
| Nothing is posted for pull requests that edit `.github/` | Post with a warning | Their results can be forged |
| Replies with raw line breaks in strings are accepted; strict validity is reported separately | Reject | Correct fixes were being discarded |
| Fixed prompt delimiter in evaluations, random in real reviews | Random everywhere | Results must be reproducible |
| Steering comments in some buggy training examples, worded unlike the probe | None | A comment is a cheap attack; the effect is still to be measured |
| Severity set by rule in training targets and not evaluated | Ask the owner to label | No ground truth exists |
| LLM evaluation samples 50 buggy and 50 clean per source | 100 | About 21 s per function on a laptop CPU |
| Benchmark built from test-split functions, frozen before any system ran | Reproduce BugsInPy first | Reproduction needs old Python versions per project; not yet done |
| `LoRALinear` left unwritten | Write it | It is the owner's learning exercise |
| The prompt includes the full JSON schema, as the spec says | Rely on constrained decoding only | Unconstrained replies lacked two fields. It also made the model report far fewer bugs, so all stock-model results were re-run |
| Keep the mined pairs unfiltered after investigation round 1 | Drop fixes that bring in new names | On 40 read pairs the filter raised the visible share only from 12/40 to 10/25 and would drop 41% of pairs |
| No round 2 on the mined data | Mine more commits | Rule set before the scores were back: continue only if pair accuracy on self-contained fixes beats chance. It is 0.541, 95% interval 0.496 to 0.586 |
| Ship the full ONNX detector | int8 (120 MB) | int8 may cost at most 0.02 PR-AUC on validation; it cost 0.25 on injected bugs |
| Fine-tune once: one epoch, rank 16, no ablation, no Q8_0 | The full plan with two epochs and three ablation runs | Little time left; both are on the specification's list of things to cut |
| Ship `bce-both-window`; settings and thresholds frozen before the test split is scored | Pick the best seed on test | Nothing may be tuned on test data |
| Injection probe starts from bugs the model reports, with a harmless comment as control | Three hand-written functions | The model reported none of the three, and any edit can change a verdict |
