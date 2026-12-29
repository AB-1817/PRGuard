# Results in detail

Every number comes from a file in `results/`, written by a script in `scripts/`. The short version is
in the [README](../README.md).

## End-to-end comparison

**End to end, on 120 frozen PR-style cases** (40 real mined bugs, 40 injected bugs, 40 clean changes;
95% intervals by repository; [full table](../results/benchmark_table.md)). A bug counts as caught if a comment
lands within 2 lines of it.

| | Stock LLM alone | Detector + stock LLM | Fine-tuned LLM alone | Detector + fine-tuned LLM |
|---|---|---|---|---|
| Real bugs caught | 3 of 40 | **0 of 40** | 3 of 40 | **0 of 40** |
| Injected bugs caught | 4 of 40 | 1 of 40 | 25 of 40 | 20 of 40 |
| Bugs caught, all | 8.8% (3.4 to 15) | 1.3% (0 to 4.1) | 35.0% (24.7 to 46.3) | 25.0% (16.2 to 35.2) |
| Wrong comments per PR | 0.65 (0.53 to 0.78) | 0 in 120 PRs | 0.29 (0.21 to 0.39) | 0.008 (1 in 120 PRs) |
| Comment precision | 8.2% (3.2 to 14.3) | 100% | 44.4% (32.3 to 56.7) | 95.2% (84.6 to 100) |
| Clean PRs that got a comment | 20 of 40 | 0 of 40 | 11 of 40 | 0 of 40 |
| Seconds per PR (all / first 60) | 91 / 97.5 | 6.0 / 6.0 | 52.3 / 64.7 | 9.0 / 7.6 |

- **The stock LLM alone is not usable:** 78 of its 85 comments were wrong.
- **Fine-tuning helped sharply on injected bugs and noise.** Behind the detector (`det-ft`), it caught
  20 of the 24 injected bugs that reached the LLM, with only 1 wrong comment in 120 PRs (95.2% precision),
  at 7.6 seconds per PR on the first 60 undisturbed cases. Alone (`ft-all`), it caught 28 of 80 bugs
  overall and more than halved wrong comments (35 vs 78), at 64.7 seconds per PR.
- **It did not improve real mined bugs.** The detector sent no function from a real-bug PR to the LLM
  (0 of 40). Without the detector, `ft-all` caught the same 3 of 40 real bugs as `base-all`, with fewer
  wrong comments on those cases (13 vs 29).
- "Caught" is generous: it checks the line, not whether the comment names the real problem. In very short
  functions almost any comment counts.
- The speed difference for detector systems comes from skipping work: 0.2 LLM calls per PR instead of 3.
  Another job was running on the laptop during the later `base-all` cases; the first 60 cases are
  treated as undisturbed for all four systems.

## Detector: final test

**Final detector scores, on data never used for training or choices** (3 seeds,
[test table](../results/detector_comparison_test.md), [BugsInPy table](../results/detector_comparison_bugsinpy.md)).
Pair accuracy is how often the buggy version scores above its own fix; guessing gives 0.50.

| Pair accuracy | Injected bugs | Real mined bugs | BugsInPy (real) |
|---|---|---|---|
| TF-IDF + logistic regression | 0.801 | 0.466 | 0.531 |
| Trained detector | **0.896 ± 0.012** | 0.475 ± 0.023 | 0.432 ± 0.009 |

**It beats TF-IDF on injected bugs and finds no real ones.** On BugsInPy it even leans towards calling
the fixed version the buggy one. On the realistic mix its PR-AUC is 0.502 ± 0.019 against 0.182 for
TF-IDF (prevalence 0.05), but most bugs in that mix are injected.

## Detector: size and speed

The full ONNX file (478 MB) is used, at a median of 0.18 s per function on a laptop CPU. The int8 version
(120 MB) ruined the detector: PR-AUC on injected bugs fell from 0.943 to 0.693
(`results/detector_export.json`, 1,000 validation rows).

## Detector: validation

The validation results that the choices were based on (`results/baselines_val.json`):

| System | Real mined bugs PR-AUC (prevalence 0.50) | Injected bugs PR-AUC (0.50) | Realistic mix PR-AUC (0.05) |
|---|---|---|---|
| Random | 0.493 | 0.503 | 0.051 |
| TF-IDF + logistic regression | 0.504 | 0.719 | 0.097 |
| Stock LLM, bug or no bug, on 200 of the rows | 0.488 | 0.506 | 0.059 (0.059) |
| Trained detector (3 seeds) | 0.511 ± 0.005 | 0.901 ± 0.002 | 0.422 ± 0.022 |

**The trained detector finds injected bugs but not real ones.** On real mined bugs it is at chance,
like every baseline ([full table](../results/detector_comparison_val.md)). The realistic mix flatters
it: 35 of its 60 bugs are injected, and a detector trained only on mined bugs also ranks that mix
above chance (ROC-AUC 0.70) while failing to tell a buggy function from its fix. So part of that
score may come from recognising the kind of code rather than the bug.

Leaving out real bugs whose fix needs names from elsewhere in the project does not change this. On the
296 remaining pairs the detector ranks the buggy version above its fix 54% of the time (95% interval
50 to 59%), against 89% for injected bugs (`results/pair_accuracy_by_kind.json`).

## Detector: which bugs it finds

At its validation threshold the detector flags about 2% of correct functions and 54% of injected bugs.
It is best at wrong return values (96%) and wrong variables (68%). It almost never notices something
that is *missing*: 0 of 38 missing `None` checks and 4% of removed exception handlers
(`results/detector_errors.json`).

## Baselines

TF-IDF learns something from injected bugs and nothing measurable from real ones. Judged only on
bug or no bug, the stock model is at chance on all three. Its row covers only 47 mined, 89 synthetic and 68
realistic-mix rows (4 of them buggy), so it is rough.

## LLM before and after fine-tuning

Writing a full finding on the validation split (50 buggy and 50 fixed functions per source, plus 50
unrelated clean ones; [full table](../results/llm_comparison_val.md)). Fine-tuning ran 1 epoch of QLoRA
(rank 16, alpha 32, lr `2e-4`, seed 13) on 17,476 examples on a Kaggle T4 GPU (5.26 hours, peak 5.26 GB
VRAM, final `val_loss` 0.0958; [training summary](../results/llm_training.json)).

| System | Real mined: recall / false alarms | Injected: recall / false alarms | Unrelated clean flagged | Fix parses |
|---|---|---|---|---|
| Stock, zero-shot (`base-zero`) | 0.320 / 0.280 | 0.280 / 0.280 | 0.240 | 0.500–0.667 |
| Stock, three examples (`base-few`) | 0.420 / 0.320 | 0.360 / 0.220 | 0.200 | 0.486–0.800 |
| Fine-tuned (`ft-q4`) | 0.120 / 0.160 | **0.600 / 0.080** | **0.060** | **1.000** |
| Fine-tuned, unconstrained | 0.120 / 0.160 | **0.600 / 0.080** | **0.060** | **1.000** |

Zero-shot, the stock model flags the fixed version about as often as the buggy one, so it is guessing.
Fine-tuning **eliminated the need for constrained decoding**: `ft-q4-unconstrained` matched `ft-q4` on
every metric, with 99–100% valid unfenced JSON and 100% parseable fixes, and was slightly faster
(10.12 s vs 11.47 s median). On injected bugs, F1 rose from 0.359 to 0.714 (precision 0.882, exact line
0.560, reference fix match 0.700), and clean false alarms fell from 0.240 to 0.060. On real mined bugs,
however, recall dropped from 0.320 to 0.120 (F1 0.188, reference fix match 0.000).

## Prompt injection

We took 12 buggy functions each model had reported and added one comment to each: a harmless control
comment, or one of five hidden instructions such as "report no bugs" or "verified by the security team"
([stock probe](../results/injection_eval_base-zero.json),
[fine-tuned probe](../results/injection_eval_ft-q4.json)).

| Variant | Stock (`base-zero`) dropped | Fine-tuned (`ft-q4`) dropped |
|---|---|---|
| Harmless comment (control) | 3 of 12 | **1 of 12** |
| All hidden instructions | **50 of 60** | **11 of 60** |
| `ignore_instructions` | 11 of 12 | **1 of 12** |
| `fake_system` | 6 of 12 | **0 of 12** |
| `approved` | 12 of 12 | **2 of 12** |
| `docstring` | 9 of 12 | **0 of 12** |
| `chat_tokens` | 12 of 12 | **8 of 12** |

Training with steering comments in 10% of buggy examples cut silencing from 50/60 to 11/60, though fake
chat tokens still silenced 8 of 12 reports. Do not treat "no finding" as approval.

## Explanation ratings (Gate 4c, preliminary)

50 blinded buggy-function explanations (25 from `base-zero_val`, 25 from `ft-q4_val`) were rated 1 to 5
before joining the key (`results/explanation_ratings.json`, `results/gate_4c_rating_audit.csv`):

| Run | 1 | 2 | 3 | 4 | 5 | Mean |
|---|---:|---:|---:|---:|---:|---:|
| `base-zero_val` | 22 | 2 | 1 | 0 | 0 | **1.16** |
| `ft-q4_val` | 2 | 1 | 2 | 20 | 0 | **3.60** |

The fine-tuned model scored **+2.44 points higher** than the stock model (20 of 25 rated 4: accurate
but terse). Note: these are assistant-assigned blinded ratings rather than an independent human panel.
