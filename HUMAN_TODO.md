# Waiting on you

Gates 0, 1, 2 and 3a are done. Do the steps below roughly in this order. Durations marked
"estimate" have not been measured.

## 0. Decide and tell me (5 minutes)
- Licence: Apache-2.0 (chosen, added).
- Hugging Face username: `AB1817` (given).
- **Push.** Nothing has been pushed since the training loop. CI, the workflows and the demo site
  only work after `git push`. The Kaggle steps do not need it.

## 1. Gate 3b: train the three final detector runs (your time 10 min; run about 2 hours, estimate)
The first session finished all 7 runs, but its files were lost when it closed. The choice of
settings stands; only the three final runs are trained again.
1. In the old notebook: File, Download Notebook. It holds the printed scores of all 7 runs.
2. Create, New Notebook, File, Import Notebook: `notebooks/train_detector_final_kaggle.ipynb`.
3. Add Input: `prguard-data`. Accelerator **GPU T4 x2**, Internet **on**.
4. Do not run the cells. **Save Version**, choose **Save & Run All**, Save. The browser can be
   closed; the files stay with the saved version.
5. When it is finished, open the version's Output and download `detector_runs.zip`.

**Backup, only if Kaggle stays queued:** Google Colab (about 2 h 40 min, estimate; tab open and
laptop awake all the time).
1. In Google Drive, make a folder named exactly `prguard`. Upload `prguard_code.zip`,
   `train.parquet` and `val.parquet` from `data/kaggle_upload/`.
2. On colab.research.google.com: File, Upload notebook,
   `notebooks/train_detector_final_colab.ipynb`.
3. Runtime, Change runtime type, **T4 GPU**. Then Runtime, **Run all**, and allow Drive access.
4. After a disconnect, choose Run all again. Finished runs are skipped.
5. When it prints `READY`, download the three zips from `prguard/detector_runs` in Drive.

Then I run the test-set evaluation, BugsInPy, error analysis and export here.

## 2. Gate 4a: write `LoRALinear` (1 to 2 hours)
`docs/learn/LORA.md` has the task and hints. Done when
`uv run --no-sync pytest tests/exercises -q` passes. It is not needed for step 3.

## 3. Gate 4b: fine-tune the model (your time 10 min; run 4 to 8 hours with scoring, estimate)
1. On Kaggle: Create, New Notebook, File, Import Notebook: `notebooks/finetune_one_click.ipynb`.
2. Add Input: `prguard-data`. Accelerator **GPU T4 x2**, Internet **on**.
3. Do not run the cells. **Save Version**, **Save & Run All**, Save.
4. Within about 30 minutes of starting, the log should say `SMOKE TEST PASSED`. If not, send the log.
5. When it says `READY`, download `model-q4_k_m.gguf` and `llm_results.zip` from the Output.

Backup on Colab: put all five files of `data/kaggle_upload/` in the Drive folder `prguard`, upload
the same notebook, T4 GPU, Run all. Results go to `prguard/finetuned` in Drive.

`train_llm_kaggle.ipynb` and `eval_llm_kaggle.ipynb` are the longer version, with the ablation and Q8_0.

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
