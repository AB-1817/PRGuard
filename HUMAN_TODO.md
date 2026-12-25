# Waiting on you

Gates 0 and 1 are done.

## Small items
- Choose a licence for this repository (Apache-2.0 is suggested).
- Send your Hugging Face username (needed before publishing a model).

## Gate 2 - audit the mined labels (about 2 to 3 hours, any time)
1. Open `data/processed/audit_100.csv` in Excel or a text editor.
2. For each row compare `before` with `after`. In `is_real_bug_fix(y/n)` write `y` only if `before`
   has a real bug that `after` fixes. New features, refactors, style changes and dependency or API
   updates are `n`. If unsure, write `?` and add a note.
3. Save as CSV under the same name and tell me. Back the file up: it is not committed to git.
