# LLM comparison, val split

Written by `scripts/llm_table.py`.

| System | Source | n | Usable reply | Strict JSON | JSON without fence | Precision | Recall | F1 | False alarms | Line exact | Line ±2 | Fix parses |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| base-few | mined | 100 | 0.940 | 0.910 | 0.910 | 0.559 | 0.380 | 0.452 | 0.300 | 0.100 | 0.140 | 0.559 |
| base-zero-unconstrained (unconstrained) | mined | 100 | 0.000 | 0.000 | 0.910 | - | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | - |
| base-zero | mined | 100 | 0.980 | 0.840 | 0.840 | 0.537 | 0.880 | 0.667 | 0.760 | 0.240 | 0.440 | 0.700 |
| base-few | synthetic | 100 | 0.990 | 0.950 | 0.950 | 0.680 | 0.340 | 0.453 | 0.160 | 0.080 | 0.140 | 0.667 |
| base-zero-unconstrained (unconstrained) | synthetic | 100 | 0.000 | 0.000 | 0.920 | - | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | - |
| base-zero | synthetic | 100 | 0.930 | 0.720 | 0.720 | 0.500 | 0.840 | 0.627 | 0.840 | 0.160 | 0.480 | 0.816 |
| base-few | clean | 50 | 1.000 | 0.980 | 0.980 | 0.000 | - | - | 0.160 | - | - | 0.750 |
| base-zero-unconstrained (unconstrained) | clean | 50 | 0.000 | 0.000 | 0.900 | - | - | - | 0.000 | - | - | - |
| base-zero | clean | 50 | 0.940 | 0.840 | 0.840 | 0.000 | - | - | 0.720 | - | - | 0.844 |
