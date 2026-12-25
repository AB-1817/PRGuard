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
