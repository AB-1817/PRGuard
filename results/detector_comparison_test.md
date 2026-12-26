# Detector comparison, test split

Written by `scripts/detector_table.py`. Where several seeds exist: mean ± standard deviation.

| System | Subset | n | Prevalence | PR-AUC | ROC-AUC | F1 | Recall at precision 0.5 | Calibration error | Pair accuracy |
|---|---|---|---|---|---|---|---|---|---|
| random_at_prior | mined | 1048 | 0.500 | 0.492 | 0.484 | 0.667 | 1.000 | 0.161 | 0.484 |
| tfidf_logreg | mined | 1048 | 0.500 | 0.501 | 0.499 | 0.022 | 1.000 | 0.095 | 0.466 |
| detector (final, over seeds) | mined | 1048 | 0.500 | 0.510 ± 0.006 | 0.501 ± 0.004 | 0.039 ± 0.011 | 1.000 ± 0.000 | 0.153 ± 0.018 | 0.475 ± 0.023 |
| random_at_prior | synthetic | 1520 | 0.500 | 0.501 | 0.503 | 0.667 | 1.000 | 0.161 | 0.503 |
| tfidf_logreg | synthetic | 1520 | 0.500 | 0.698 | 0.675 | 0.244 | 1.000 | 0.042 | 0.801 |
| detector (final, over seeds) | synthetic | 1520 | 0.500 | 0.900 ± 0.002 | 0.882 ± 0.002 | 0.691 ± 0.007 | 1.000 ± 0.000 | 0.038 ± 0.019 | 0.896 ± 0.012 |
| random_at_prior | realistic | 1269 | 0.050 | 0.051 | 0.516 | 0.095 | 0.000 | 0.289 | - |
| tfidf_logreg | realistic | 1269 | 0.050 | 0.182 | 0.655 | 0.212 | 0.143 | 0.354 | - |
| detector (final, over seeds) | realistic | 1269 | 0.050 | 0.502 ± 0.019 | 0.871 ± 0.002 | 0.499 ± 0.015 | 0.444 ± 0.027 | 0.231 ± 0.037 | - |
