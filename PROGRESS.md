# Progress

## Current state
The three final detector runs are trained (Colab) and match the first session. The LLM is not
fine-tuned yet. Two of the four systems are compared end to end (`results/benchmark_table.md`): stock model
alone 7 of 80 bugs caught and 78 wrong comments; detector + stock model 1 and 0. Commits since the training loop are local; nothing new is pushed.

## Phases
| Phase | Built | Still open |
|---|---|---|
| 0 Scaffold | done | CI result on GitHub not confirmed since the earlier push |
| 1 End to end | done (Gate 1) | |
| 2 Dataset | done (Gate 2) | |
| 3 Detector | loop, training and experiment scripts, export, runtime, notebooks; three final runs; test, BugsInPy, error analysis | publish, then pin in `configs/runtime.yaml` and `config.py` and re-record the CI gate |
| 4 Fine-tuning | data, QLoRA script, evaluation, notebooks, `LoRALinear` exercise | Gates 4a, 4b, 4c |
| 5 Retrieval, sandbox | done; attack tests pass | retrieval ablation (needs the fine-tuned model) |
| 6 Action | done and tested with a fake GitHub | Gate 6 on a real repository and a fork |
| 7 Evaluation | 120 frozen cases, runner, report, CI gate | `ft-all` and `det-ft`; BugsInPy reproductions; hand audit of a sample of "caught" |
| 8 Release | site, README, case study, interview notes with over 30 questions, resume bullets | fine-tuned results, Gate 8 |

## Next
1. Owner: `HUMAN_TODO.md`.
2. Owner: fine-tuning (Gate 4b, `finetune_one_click.ipynb`). Then `scripts/after_finetuning.py`.
3. Publish the detector after approval, then install it in the Action.

## Open problems
- The detector sends no function from the 40 real-bug cases to the LLM, so no LLM can catch them behind it.
  The threshold must not be changed because of this: these are test cases.
- `base-all` timings after about case 74 were taken while another job used the processor
  (`results/benchmark/timing_note.json`). Rerun on an idle machine if exact speed matters.
- Hidden instructions silence the stock model: 50 of 60 reports dropped, against 3 of 12 with a
  harmless comment (`results/injection_eval_base-zero.json`). Training data has steering comments in
  10% of buggy examples; repeat the probe on the fine-tuned model to see if that helps.
- The random delimiter alone can change a verdict, so a real review is not repeatable.
- The stock model's verdicts depend heavily on prompt wording. Zero-shot, it calls most
  bugs "off by one", the first type in the schema (`reported_types` in `results/llm/`).
- Without constrained decoding every reply is wrapped in a code fence, which the parser rejects.
- int8 breaks the detector: injected PR-AUC 0.943 to 0.693 on 1,000 validation rows, nothing above the
  threshold (`results/detector_export.json`). Per-channel, reduced-range and MatMul-only variants were
  tried by hand and also flagged nothing, so the full ONNX file (478 MB) is shipped.
- Training functions are shorter than real ones (median 12 lines against 26 in BugsInPy).
- The trained detector is at chance on real mined bugs (PR-AUC 0.511 at prevalence 0.50), like TF-IDF.
  Round 1 (`results/mined_analysis.json`): in 40 pairs read by an AI, 7 bugs were visible in the
  function alone, 5 more to someone who knows the library, 22 needed outside knowledge and 6 were
  not bugs. An automatic filter (`data/fix_kind.py`) separates them poorly, so the training data was
  not changed. On the trained runs, pair accuracy is 0.541 on self-contained fixes (95% interval 0.496
  to 0.586) and 0.465 on fixes with outside names. Chance is not ruled out, so there is no round 2.
- Worst detector mistakes (`results/detector_errors.json`, read by an AI): 7 of 30 false alarms are
  inner functions using names of the enclosing one, which the detector never sees. Of 30 missed bugs,
  11 are something missing, 13 need project knowledge, 4 are visible, 2 are not bugs.
- The realistic validation mix may reward recognising mined code instead of bugs: the mined-only
  detector reaches ROC-AUC 0.70 there but 0.49 on buggy/fixed pairs.
- Label noise: 9 of 100 pairs wrong in the owner's audit; a separate AI screen suggests more.
- Fine-tuning data has no retrieved context, but the reviewer adds it.
- Benchmark cases have no tests, so they cannot show verification statuses.
- One model reply was unusable for an unknown reason in an early run; the known cause (raw line
  breaks in strings) is fixed.
- The detector scripts ran on Kaggle (Python 3.13, T4). The fine-tuning scripts have not.
