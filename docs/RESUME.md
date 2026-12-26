# Resume bullets

Every number comes from a file in `results/`. Update them after the fine-tuned model is measured.

- Built PRGuard, a GitHub Action that reviews Python pull requests with small models on a free CPU runner.
  It tests suggested fixes in a locked-down Docker sandbox and posts comments from a separate job that never
  runs pull request code.
- Trained a UniXcoder bug detector in plain PyTorch on 29,448 functions, split by repository to prevent
  leakage. It ranks an injected bug above its fix in 90% of unseen pairs, against 80% for TF-IDF. The tests
  also showed that it stays at chance on real bugs.
- Benchmarked the reviewer on 120 pull-request-style cases with paired bootstrap intervals. Putting the
  detector in front of a 1.5B LLM cut the time per review from 91 to 6 seconds on a laptop CPU and wrong
  comments from 0.65 to 0 per case, but bugs caught fell from 8.8% to 1.3%.

Sources: `dataset_report.json`, `detector_comparison_test.md`, `benchmark_table.md`.

**If asked "so does it work?"** Not as a bug finder yet. The value is in the measurement: it shows that
scores on injected bugs do not carry over to real ones.
