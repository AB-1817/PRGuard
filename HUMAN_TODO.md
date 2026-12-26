# Waiting on you

Gates 0, 1, 2 and 3a are done. Do the steps below roughly in this order. Durations marked
"estimate" have not been measured.

## 0. Decide and tell me (5 minutes)
- **Licence** for this repository (Apache-2.0 is suggested).
- **Hugging Face username** (needed before anything is published).
- **Push.** Nothing has been pushed since the training loop. CI, the workflows and the demo site
  only work after `git push`. The Kaggle steps do not need it.

## 1. Gate 3b: train the detector on Kaggle (your time 15 min; run 2 to 5 hours, estimate)
1. On the laptop: `uv run --no-sync python scripts/package_kaggle.py`
2. kaggle.com, Datasets, New Dataset: upload every file in `data/kaggle_upload/`. Set it to
   **Private**. Upload nothing else: no test data, no BugsInPy, no audit sheets.
3. Code, New Notebook, File, Import Notebook: `notebooks/train_detector_kaggle.ipynb`.
4. Add Input: your dataset. Settings: Accelerator **GPU T4 x2**, Internet **on** (needs a phone
   verified account).
5. Run the cells up to the smoke test. It must end with a block of JSON and no error.
6. Then **Save Version, Save & Run All**. If the session ends early, run it again: finished
   experiments are skipped only if their output is still there, so attach the earlier output or
   tell me and we adjust.
7. Send back: `detector_runs.zip` from the output (about 1.5 GB with three seeds).
8. Also paste the smoke test output, so I can correct `requirements-train.txt` if needed.

Then I run the test-set evaluation, BugsInPy, error analysis and export here.

## 2. Gate 4a: write `LoRALinear` (1 to 2 hours)
`docs/learn/LORA.md` has the task and hints. Done when
`uv run --no-sync pytest tests/exercises -q` passes. It is not needed for step 3.

## Decide before Gate 4b: put the JSON schema in the prompt?
The spec says the prompt contains the schema. Mine only describes some fields, so "without
constrained decoding" scores 0% for the stock model, which is unfair to it. Constrained results,
which are what ships, are not affected the same way (their fields are forced).
- **Yes (recommended):** I add the schema, rebuild the training data and Kaggle upload, and re-run
  the stock-model evaluations, the injection probe and the demo reviews. Several hours of this
  laptop running.
- **No:** keep the prompt and report the unconstrained number with this explanation.

## 3. Gate 4b: fine-tune the model (your time 20 min; GPU run 4 to 8 hours, estimate)
1. Same dataset as step 1. Import `notebooks/train_llm_kaggle.ipynb`, GPU T4, Internet on.
2. Run up to the smoke test first. Then Save Version, Save & Run All.
3. If it runs out of time, run the ablation and the full run as two separate versions.
4. Import `notebooks/eval_llm_kaggle.ipynb`. **No accelerator** (saves GPU quota). Add two
   inputs: the dataset and the output of the training notebook. Save & Run All.
5. Send back: `llm_results.zip`, `ablation/*/summary.json`, `llm/final/summary.json`.
   Keep the two `.gguf` files.

## 4. Gate 4c: rate explanations and approve publishing (about 30 min)
I prepare `data/processed/rating_sheet.csv` (50 blinded items). Rate each from 1 to 5.
Then say yes or no to publishing the two models on Hugging Face.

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

## 6. After the models are trained
I run the four-system benchmark here (several hours, laptop awake), then finish the README
tables.

## 7. Gate 8: release
Review the README, `docs/CASE_STUDY.md` and the site. Enable Pages (Settings, Pages, Source:
GitHub Actions) and run the "Demo site" workflow. Approve the `v1.0.0` tag.
