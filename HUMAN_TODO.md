# Waiting on you

Gates 0, 1, 2, 3a and 3b are done. Do the steps below roughly in this order. Durations marked
"estimate" have not been measured.

## 0. Push (5 minutes)
Nothing has been pushed since the training loop. CI, the Action and the demo site only work after
`git push`. Then open the Actions tab on GitHub and check that CI is green. The Kaggle steps do not
need the push.

## 1. Gate 4a: write `LoRALinear` (1 to 2 hours)
`docs/learn/LORA.md` has the task and hints. Done when
`uv run --no-sync pytest tests/exercises -q` passes. It is not needed for step 2.

## 2. Gate 4b: fine-tune the model (your time 10 min; run 4 to 8 hours with scoring, estimate)
1. On Kaggle: Create, New Notebook, File, Import Notebook: `notebooks/finetune_one_click.ipynb`.
2. Add Input: `prguard-data`. Accelerator **GPU T4 x2**, Internet **on**.
3. Do not run the cells. **Save Version**, **Save & Run All**, Save.
4. Within about 30 minutes of starting, the log should say `SMOKE TEST PASSED`. If not, send the log.
5. When it says `READY`, download `model-q4_k_m.gguf` and `llm_results.zip` from the Output.

Backup on Colab: put all five files of `data/kaggle_upload/` in the Drive folder `prguard`, upload
the same notebook, T4 GPU, Run all. Results go to `prguard/finetuned` in Drive.

`train_llm_kaggle.ipynb` and `eval_llm_kaggle.ipynb` are the longer version, with the ablation and Q8_0.

## 3. After fine-tuning: one command (3 to 4 hours, estimate; laptop awake)
With the two files from step 2 in your Downloads folder, in the VS Code terminal:
```
$d = "$HOME\Downloads"
uv run --no-sync python scripts/after_finetuning.py --model "$d\model-q4_k_m.gguf" --results "$d\llm_results.zip"
```
It can be started again if it stops. It writes `results/llm_comparison_val.md`,
`results/benchmark_table.md`, `results/injection_eval_ft-q4.json` and the rating sheet of step 4.
Then add the new numbers to `docs/RESULTS.md` (where it says TBD) and to the comparison table and
"Answer so far" in the README. After rating:
`uv run --no-sync python scripts/make_rating_sheet.py --score`.

## 4. Gate 4c: rate explanations and approve publishing (about 30 min)
Step 3 writes `data/processed/rating_sheet.csv` (50 blinded items). Rate each from 1 to 5.

Publishing the models is your decision. Fill in the metrics of the review model in `docs/MODEL_CARDS.md`
first. `scripts/publish_model.py` only lists the files until you add `--yes`; its first lines show how to
run it.

After an upload, install the model in the Action:
1. Copy the settings the script prints into both `configs/runtime.yaml` and `src/prguard/config.py`.
2. Run `uv run --no-sync python scripts/eval_gate.py --record`, so CI compares against the new model.
3. Change the status text at the top of the README, commit and push.

## 5. Gate 6: try the Action on another repository (30 min)
Needs the push first.
1. In `prguard-playground`, replace the old workflow with copies of `templates/review.yml`
   (as `.github/workflows/prguard.yml`) and `templates/post-comments.yml`
   (as `.github/workflows/prguard-comments.yml`). Commit both to `main`.
2. Open a pull request with a small bug and a test that fails because of it. Expect: a green
   check, then a comment from `github-actions`.
3. Push a second commit to the same PR. Expect: the comments are updated, not duplicated.
4. **Fork PR:** from a second GitHub account (you cannot fork your own repository), fork it and
   open a pull request. Expect the same as in 2.
5. Send back the two PR links, or the job logs if something fails.

## 6. Gate 8: release
Review the README, `docs/CASE_STUDY.md`, `docs/RESUME.md` and the site. Enable Pages (Settings, Pages, Source:
GitHub Actions) and run the "Demo site" workflow. Approve the `v1.0.0` tag.
