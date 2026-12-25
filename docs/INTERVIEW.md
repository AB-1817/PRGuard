# Interview notes

## Phase 0: plan and scaffold
**Summary.** Fixed the data models, checked limits and licences, and set up lint, types and tests
before writing pipeline code.

**Trade-offs.** Free CPU inference keeps cost at zero but limits model size. Returning a whole fixed
function costs more output tokens than a diff but avoids wrong line numbers.

1. **Why Pydantic schemas first?** Every stage exchanges these objects, and the posting job must
   validate untrusted JSON against them.
2. **Why two workflows?** The job that runs PR code has no write access; the job with write access
   never runs PR code.
3. **Is schema validation enough for the artifact?** No. It checks shape, not truth. A PR that edits
   the workflow can forge a well-formed result.
4. **Why pin model revisions and Action SHAs?** Names and tags can move; hashes cannot.
5. **What is data leakage here?** The same code, pair or repository in both training and test, or a
   signal such as formatting that reveals the label.

## Phase 2: dataset
**Summary.** Built buggy/clean examples from fix commits and injected bugs, added untouched
functions, removed near duplicates and split by repository. Counts are in `DATASET_CARD.md`.

**Trade-offs.** Mined bugs are real but their labels are noisy. Synthetic bugs have exact labels
but may be unlike real ones, so results are reported separately.

1. **Why split by repository and not by function?** Code from one project shares style and copies;
   a function-level split would let the model recognise the project.
2. **Why are both halves of a pair in one split?** They are almost identical. Splitting them would
   leak the answer.
3. **Why edit with libcst instead of `ast.unparse`?** `unparse` reformats and drops comments, so
   the model could detect the formatting instead of the bug.
4. **What is the shortcut check?** A classifier given only length, tokens and comments. If it
   predicts the label well, the data leaks through surface features.
5. **Why a realistic-prevalence subset?** Most functions in a PR are fine. A threshold chosen on
   balanced data would raise far too many false alarms.

## Phase 1: thin end-to-end version
**Summary.** A PR in a test repository was reviewed on a free runner by a placeholder detector and
the stock model. The speed is acceptable; the review quality is not yet.

**Trade-offs.** A 4-bit 1.5B model loads and answers in seconds on CPU, but is weak without
fine-tuning. Building the whole path first showed this before any training time was spent.

1. **Why build end to end before training?** To find limits of the runner and integration bugs
   while they are cheap to fix.
2. **Why constrain the output to a JSON schema?** Later steps parse it. It guarantees the shape,
   not that the content is right.
3. **Why does the model return the whole function?** Small models often number diff lines wrongly.
4. **Why `continue-on-error`?** A broken reviewer must not block a merge. The cost is that a green
   check does not prove a review happened.
5. **Why pin the model revision?** So a result can be traced to exact weights.
