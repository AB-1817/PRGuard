# LLM comparison, val split

Written by `scripts/llm_table.py`.

| System | Source | n | Usable reply | Strict JSON | JSON without fence | Schema without fence | Precision | Recall | F1 | False alarms | Line exact | Line ±2 | Fix parses |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| base-few | mined | 100 | 0.950 | 0.920 | 0.920 | 0.950 | 0.568 | 0.420 | 0.483 | 0.320 | 0.060 | 0.140 | 0.486 |
| base-zero-unconstrained (unconstrained) | mined | 100 | 0.000 | 0.000 | 0.930 | 0.410 | - | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | - |
| base-zero | mined | 100 | 1.000 | 0.920 | 0.920 | 1.000 | 0.533 | 0.320 | 0.400 | 0.280 | 0.080 | 0.160 | 0.500 |
| ft-q4-unconstrained (unconstrained) | mined | 100 | 0.990 | 0.990 | 0.990 | - | 0.429 | 0.120 | 0.188 | 0.160 | 0.040 | 0.040 | 1.000 |
| ft-q4 | mined | 100 | 0.990 | 0.990 | 0.990 | - | 0.429 | 0.120 | 0.188 | 0.160 | 0.040 | 0.040 | 1.000 |
| base-few | synthetic | 100 | 0.990 | 0.950 | 0.950 | 0.990 | 0.621 | 0.360 | 0.456 | 0.220 | 0.080 | 0.160 | 0.655 |
| base-zero-unconstrained (unconstrained) | synthetic | 100 | 0.000 | 0.000 | 0.950 | 0.480 | - | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | - |
| base-zero | synthetic | 100 | 0.970 | 0.830 | 0.830 | 0.970 | 0.500 | 0.280 | 0.359 | 0.280 | 0.000 | 0.100 | 0.667 |
| ft-q4-unconstrained (unconstrained) | synthetic | 100 | 0.990 | 0.980 | 0.980 | - | 0.882 | 0.600 | 0.714 | 0.080 | 0.560 | 0.560 | 1.000 |
| ft-q4 | synthetic | 100 | 0.990 | 0.980 | 0.980 | - | 0.882 | 0.600 | 0.714 | 0.080 | 0.560 | 0.560 | 1.000 |
| base-few | clean | 50 | 1.000 | 0.960 | 0.960 | 1.000 | 0.000 | - | - | 0.200 | - | - | 0.800 |
| base-zero-unconstrained (unconstrained) | clean | 50 | 0.000 | 0.000 | 0.960 | 0.580 | - | - | - | 0.000 | - | - | - |
| base-zero | clean | 50 | 1.000 | 0.900 | 0.900 | 1.000 | 0.000 | - | - | 0.240 | - | - | 0.500 |
| ft-q4-unconstrained (unconstrained) | clean | 50 | 1.000 | 1.000 | 1.000 | - | 0.000 | - | - | 0.060 | - | - | 1.000 |
| ft-q4 | clean | 50 | 1.000 | 1.000 | 1.000 | - | 0.000 | - | - | 0.060 | - | - | 1.000 |
