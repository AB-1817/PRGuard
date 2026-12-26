# Detector comparison, val split

Written by `scripts/detector_table.py`. Where several seeds exist: mean ± standard deviation.

| System | Subset | n | Prevalence | PR-AUC | ROC-AUC | F1 | Recall at precision 0.5 | Calibration error | Pair accuracy |
|---|---|---|---|---|---|---|---|---|---|
| random_at_prior | mined | 962 | 0.500 | 0.493 | 0.485 | 0.667 | 1.000 | 0.161 | 0.485 |
| tfidf_logreg | mined | 962 | 0.500 | 0.504 | 0.505 | 0.028 | 1.000 | 0.083 | 0.507 |
| stock_llm_zeroshot | mined | 47 | 0.532 | 0.488 | 0.350 | 0.244 | 1.000 | 0.660 | 0.500 |
| detector (final, over seeds) | mined | 962 | 0.500 | 0.511 ± 0.005 | 0.503 ± 0.002 | 0.051 ± 0.010 | 1.000 ± 0.000 | 0.147 ± 0.022 | 0.511 ± 0.007 |
| bce-both | mined | 962 | 0.500 | 0.514 | 0.505 | 0.016 | 1.000 | 0.142 | 0.514 |
| bce-mined | mined | 962 | 0.500 | 0.494 | 0.486 | 0.446 | 1.000 | 0.173 | 0.407 |
| bce-synthetic | mined | 962 | 0.500 | 0.508 | 0.499 | 0.020 | 1.000 | 0.292 | 0.507 |
| focal-both | mined | 962 | 0.500 | 0.511 | 0.502 | 0.016 | 1.000 | 0.096 | 0.484 |
| random_at_prior | synthetic | 1556 | 0.500 | 0.503 | 0.506 | 0.667 | 1.000 | 0.161 | 0.506 |
| tfidf_logreg | synthetic | 1556 | 0.500 | 0.719 | 0.692 | 0.286 | 1.000 | 0.035 | 0.787 |
| stock_llm_zeroshot | synthetic | 89 | 0.528 | 0.506 | 0.442 | 0.239 | 1.000 | 0.573 | 0.500 |
| detector (final, over seeds) | synthetic | 1556 | 0.500 | 0.901 ± 0.002 | 0.881 ± 0.003 | 0.695 ± 0.007 | 1.000 ± 0.000 | 0.040 ± 0.020 | 0.892 ± 0.012 |
| bce-both | synthetic | 1556 | 0.500 | 0.898 | 0.879 | 0.637 | 1.000 | 0.042 | 0.889 |
| bce-mined | synthetic | 1556 | 0.500 | 0.515 | 0.528 | 0.259 | 1.000 | 0.241 | 0.586 |
| bce-synthetic | synthetic | 1556 | 0.500 | 0.900 | 0.884 | 0.671 | 1.000 | 0.086 | 0.888 |
| focal-both | synthetic | 1556 | 0.500 | 0.897 | 0.877 | 0.649 | 1.000 | 0.081 | 0.883 |
| random_at_prior | realistic | 1201 | 0.050 | 0.051 | 0.507 | 0.095 | 0.000 | 0.289 | - |
| tfidf_logreg | realistic | 1201 | 0.050 | 0.097 | 0.608 | 0.137 | 0.067 | 0.346 | - |
| stock_llm_zeroshot | realistic | 68 | 0.059 | 0.059 | 0.391 | 0.000 | 0.000 | 0.265 | - |
| detector (final, over seeds) | realistic | 1201 | 0.050 | 0.423 ± 0.021 | 0.850 ± 0.005 | 0.421 ± 0.021 | 0.339 ± 0.025 | 0.233 ± 0.034 | - |
| bce-both | realistic | 1201 | 0.050 | 0.399 | 0.835 | 0.434 | 0.317 | 0.234 | - |
| bce-mined | realistic | 1201 | 0.050 | 0.102 | 0.700 | 0.192 | 0.000 | 0.228 | - |
| bce-synthetic | realistic | 1201 | 0.050 | 0.414 | 0.827 | 0.482 | 0.333 | 0.115 | - |
| focal-both | realistic | 1201 | 0.050 | 0.393 | 0.840 | 0.390 | 0.267 | 0.287 | - |
