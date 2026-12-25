# Licences

Checked 2026-12-25.

## Models and datasets

| Item | Revision | Licence | Notes |
|---|---|---|---|
| Qwen/Qwen2.5-Coder-1.5B-Instruct | 2e1fd397ee46 | Apache-2.0 | Base for fine-tuning |
| Qwen/Qwen2.5-Coder-1.5B-Instruct-GGUF | f86cb2c1fa58 | Apache-2.0 | Official quantisations, used in Phase 1 |
| microsoft/unixcoder-base | 5604afdc964f | Apache-2.0 | Weights are `pytorch_model.bin` (pickle); load with `weights_only=True` |
| bigcode/commitpackft | fc56fe33c030 | MIT (dataset card); each row has its repo licence | Python: `data/python/data.jsonl`, card lists 56,025 rows. Fields seen: commit, old_file, new_file, old_contents, new_contents, subject, message, lang, license, repos. Old loading script, so read the JSONL directly |
| soarsmu/BugsInPy | 11c5f1eea954 | **No licence file** | Evaluate locally only; do not commit or republish its contents |
| bigcode/commitpack | 5eee2c845bf8 | MIT (dataset card); each row has its repo licence | Current data source: Python shards 1-4. Extra fields over CommitPackFT: returncode, stderr |

## Repository licences inside the dataset

Across train, val and test: MIT 15702, Apache-2.0 8598, BSD-3 6756, AGPL-3.0 3412, BSD-2 1833,
LGPL-2.1 966, MPL-2.0 434, ISC 312, Unlicense 255, CC0 104, EPL 68, Artistic-2.0 39, unknown 36.
**To decide before training:** whether to drop AGPL, LGPL and unknown samples, since a model
trained on them will be published.

## Software

| Package | Version | Licence |
|---|---|---|
| pydantic | 2.14.4 | MIT |
| pyyaml | 6.0.5 | MIT |
| psutil | 7.2.2 | BSD-3-Clause |
| tree-sitter | 0.27.0 | MIT |
| tree-sitter-python | 0.25.0 | MIT |
| llama-cpp-python | 0.3.36 | MIT |
| huggingface-hub | 2.8.0 | Apache-2.0 |
| pytest / ruff / mypy | 9.2.0 / 0.17.8 / 2.5.0 | MIT |
| libcst | 1.10.0 | MIT |
| datasketch | 2.1.0 | MIT |
| scikit-learn | 1.9.1 | BSD-3-Clause |
| pyarrow | 27.0.0 | Apache-2.0 |
| numpy | 2.4.6 | BSD-3-Clause and others |
| torch | 2.16.0 (CPU) | BSD-3-Clause and others |
| transformers | 5.27.1 | Apache-2.0 |

Training libraries are recorded when `requirements-train.txt` is created.
