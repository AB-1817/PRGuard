# Detector comparison, bugsinpy split

Written by `scripts/detector_table.py`. Where several seeds exist: mean ± standard deviation.

| System | Subset | n | Prevalence | PR-AUC | ROC-AUC | F1 | Recall at precision 0.5 | Calibration error | Pair accuracy |
|---|---|---|---|---|---|---|---|---|---|
| random_at_prior | bugsinpy | 1450 | 0.500 | 0.490 | 0.480 | 0.667 | 1.000 | 0.161 | 0.480 |
| tfidf_logreg | bugsinpy | 1450 | 0.500 | 0.510 | 0.511 | 0.030 | 1.000 | 0.101 | 0.531 |
| detector (final, over seeds) | bugsinpy | 1450 | 0.500 | 0.494 ± 0.004 | 0.488 ± 0.005 | 0.026 ± 0.004 | 1.000 ± 0.000 | 0.161 ± 0.012 | 0.432 ± 0.009 |
