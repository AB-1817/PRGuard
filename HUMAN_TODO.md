# Waiting on you

Gates 0 and 1 are done.

## Small items
- Choose a licence for this repository (Apache-2.0 is suggested).
- Send your Hugging Face username (needed before publishing a model).

## Gate 2 - audit the mined labels (about 1 to 2 hours)
1. Open `data/processed/audit_100.csv` in Excel.
2. For each row, read `message`, `before` and `after`. In `is_real_bug_fix(y/n)` write `y` if
   "before" has a real bug that "after" fixes, otherwise `n`. Add a short `note` if unsure.
3. Save as CSV, keeping the same name, and say you are done.

## Gate 3a - closed
The loop is written. Read `docs/learn/TRAIN_EXPLAINED.md` and try its five questions.
