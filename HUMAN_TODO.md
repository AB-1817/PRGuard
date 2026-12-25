# Waiting on you

## Gate 0 - approve the plan and create the repo (about 10 minutes)
1. Read `docs/ARCHITECTURE.md`, especially the security and evaluation changes.
2. On https://github.com/new create a **public** repository named `PRGuard` under `AB-1817`.
   Leave it empty (no README, licence or .gitignore).
3. In `e:\PRGuard`:
   ```
   git remote add origin https://github.com/AB-1817/PRGuard.git
   git push -u origin main
   ```
4. Open the Actions tab and check that **CI** is green.
5. Send me: approval (or changes), the CI result, your Hugging Face username (needed later),
   and the licence you want (I suggest Apache-2.0).

## Gate 1 - test PR (about 15 minutes, after Gate 0)
1. Create a second public repository, `prguard-playground`, with a README.
2. On its `main` branch add `.github/workflows/prguard.yml`, copied from `templates/review.yml`,
   and a file `util.py`:
   ```python
   def average(values):
       if not values:
           return 0.0
       return sum(values) / len(values)
   ```
3. On a new branch change the last line to `return sum(values) / (len(values) - 1)` and open a PR.
4. Wait for the **PRGuard** check, then open the run's summary page.
5. Send me the whole summary (including the "Run" table) or the log of a failed step.

## Gate 2 - audit the mined labels (about 2 to 3 hours, any time)
1. Open `data/processed/audit_100.csv` in Excel or a text editor.
2. For each row compare `before` with `after`. In `is_real_bug_fix(y/n)` write `y` only if `before`
   has a real bug that `after` fixes. New features, refactors, style changes and dependency or API
   updates are `n`. If unsure, write `?` and add a note.
3. Save as CSV under the same name and tell me. Back the file up: it is not committed to git.
