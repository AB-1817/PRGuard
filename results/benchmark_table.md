# End-to-end comparison

Written by `scripts/benchmark_report.py`. 95% intervals resample repositories.

| Metric | base-all | det-base |
|---|---|---|
| Bugs caught | 0.0875 [0.0337, 0.15] | 0.0125 [0, 0.0405] |
| False positives / PR | 0.65 [0.525, 0.779] | 0 [0, 0] |
| Comment precision | 0.0824 [0.0323, 0.143] | 1 [1, 1] |
| Seconds / PR | 91 [78.7, 104] | 6.04 [4.63, 7.72] |
| LLM calls / PR | 2.96 [2.71, 3.19] | 0.2 [0.133, 0.271] |
| Tokens / PR | 2.1e+03 [1.9e+03, 2.31e+03] | 116 [71.8, 166] |
| Peak memory MB | 1829.5 | 2111.2 |

An interval of zero width comes from too few comments to resample. It is not certainty.

## Counts by kind of case

| System | Kind | Cases | Reached LLM | Got a comment | Bugs caught | Wrong comments |
|---|---|---|---|---|---|---|
| base-all | real | 40 | 40 | 26 | 3 | 29 |
| base-all | synthetic | 40 | 40 | 21 | 4 | 25 |
| base-all | clean | 40 | 40 | 20 | - | 24 |
| det-base | real | 40 | 0 | 0 | 0 | 0 |
| det-base | synthetic | 40 | 24 | 1 | 1 | 0 |
| det-base | clean | 40 | 0 | 0 | - | 0 |

## Timing

An unrelated job used about 7 processor cores from 01:37 on 2026-12-27, while base-all was near case 74 of 120. Only the first 60 cases, finished by about 01:15, are treated as undisturbed. Speed only: findings, calls and tokens do not depend on it.

- base-all, seconds / PR on the first 60 cases: 97.5
- det-base, seconds / PR on the first 60 cases: 6.04

## Paired difference from base-all

- det-base, bugs caught: -0.075 [-0.135, -0.0238]
- det-base, false positives / pr: -0.65 [-0.779, -0.525]
- det-base, comment precision: +0.918 [+0.853, +0.963]
- det-base, seconds / pr: -85 [-98.1, -72.8]
- det-base, llm calls / pr: -2.76 [-3, -2.51]
- det-base, tokens / pr: -1.98e+03 [-2.19e+03, -1.77e+03]
