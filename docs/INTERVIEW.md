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

## Phase 3: detector
**Summary.** UniXcoder with one output, trained by a loop written in plain PyTorch. Baselines,
trained with three seeds on a free GPU. It ranks injected bugs well (pair accuracy 0.90) and is at
chance on real ones (0.47 on mined bugs, 0.43 on BugsInPy).

**Trade-offs.** Function code only, no diff: safer against leakage, but the model cannot see what
changed. int8 is four times smaller, but it ruined this model (injected PR-AUC 0.94 to 0.69), so the
full ONNX file is shipped. Without measuring, a detector that flags nothing would have gone out.

1. **Why PR-AUC and not accuracy?** Bugs are rare. A model that says "clean" every time is 95%
   accurate at 5% prevalence and useless.
2. **Why no weight decay on biases and LayerNorm?** Decay pulls weights to zero to limit
   complexity; these few parameters set offsets and scales, where that pull only hurts.
3. **Why divide the loss in gradient accumulation?** Gradients add up, so each of the k small
   batches must contribute 1/k to equal one large batch.
4. **What must a checkpoint hold to resume exactly?** Model, optimizer, scheduler, scaler, step,
   position in the epoch and random state.
5. **Why choose the threshold on realistic-prevalence data?** The best cut-off depends on how
   rare bugs are.

## Phase 4: fine-tuning (prepared, not run)
**Summary.** Training examples use the same prompt as the reviewer. The loss covers the reply
only. QLoRA keeps the base model in 4 bits and trains small adapter matrices.

**Trade-offs.** No retrieved context in training, because the dataset holds single functions.
Severity has no ground truth, so it is set by rule and not evaluated.

1. **What does QLoRA add to LoRA?** The frozen weights are stored in 4-bit NF4, so a model and
   its training fit in little GPU memory.
2. **Why mask the prompt in the loss?** Otherwise the model is also trained to predict the
   question, which is not the task.
3. **Why include clean examples?** Without them the model learns that every function has a bug.
4. **Why drop long samples instead of cutting them?** A cut target teaches the model to stop in
   the middle of a function.
5. **Why evaluate the quantized file?** It is what users run; quantization can change answers.

## Phase 5: retrieval and sandbox
**Summary.** Related code is found with a simple call graph. Fixes are applied to a copy and
tested before and after in Docker.

**Trade-offs.** The call graph misses dynamic calls and says so. The build stage needs the
network, which is why it gets no secrets.

1. **Why run tests twice?** "Tests pass after the fix" means nothing if they passed before.
2. **Why is `--network none` not enough alone?** Code can still use up memory, processes or disk,
   or write where it should not; each has its own limit.
3. **Can the test result be forged?** Yes, by the code under test. It only misleads the report on
   that pull request, and nothing is merged on it.
4. **Why require the same name and decorators in a fix?** So a model reply cannot add other code
   to the file.
5. **Why cap output?** Printing forever is a denial of service even with no network.

## Phase 6: the Action
**Summary.** A read-only review job and a separate posting job that validates the artifact.

**Trade-offs.** Fork support forces the two-job design. Pull requests that edit workflows get no
comments, because their results cannot be trusted.

1. **Why not `pull_request_target`?** It runs with write access; checking out PR code there hands
   that access to a stranger.
2. **What does the posting job check?** Size, schema, PR number, head commit and head repository
   against the triggering run, and that files are part of the diff.
3. **How is model text made safe?** It only appears in code blocks and code spans, where mentions,
   links and HTML do nothing.
4. **Does prompt injection matter if output is safe?** Yes. It can suppress a finding. In a
   small probe, hidden instructions made the stock model drop 50 of 60 reports. A harmless comment
   made it drop 3 of 12, which is the control, because any edit can change a verdict.
5. **Why find old comments by a marker?** To update them instead of posting duplicates, and only
   ones written by the bot.

## Phase 7: end-to-end evaluation (two of four systems run)
**Summary.** 120 frozen PR-style cases from repositories training never saw, four systems,
paired bootstrap by repository. The stock model alone caught 7 of 80 bugs with 78 wrong comments. The
detector in front cut that to 1 bug, no wrong comments, and 6 seconds per pull request instead of 91.
The two systems with the fine-tuned model are not run yet.

**Trade-offs.** Cases are built from single functions, so they have no tests and little context.
BugsInPy bugs have not been reproduced yet.

1. **Why freeze the cases first?** So they cannot be chosen to flatter a system.
2. **Why resample repositories, not cases?** Cases from one project are not independent.
3. **Why paired differences?** Both systems see the same cases, which removes the variation
   between cases from the comparison.
4. **What counts as caught?** The right function and a line within 2 of the bug.
5. **Did the detector help?** It made the tool fast and quiet, but it caught fewer bugs: 1 of 80 instead
   of 7. No wrong comments sounds good, but a tool that never comments also has none.

## General questions
1. **Why not just use GitHub Copilot?** It is a better reviewer. This project asks what is
   possible at zero cost, on the runner itself, with no code leaving GitHub, and measures it.
2. **What was the hardest problem?** Getting training data that looks like real review input.
3. **How do you know there is no leakage?** Splits by repository, pairs kept together, near
   duplicates removed, BugsInPy projects removed, a shortcut classifier near chance, and tests
   that fail on overlap. It reduces the risk; it cannot prove absence.
4. **What would you do with money?** A larger model and a GPU for inference, and paid labelling.
5. **What would you do next?** Train on multi-function context, and measure on newer bugs that
   the base model cannot have seen.
