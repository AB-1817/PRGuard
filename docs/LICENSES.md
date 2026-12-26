# Licences

Checked 2026-12-25.

PRGuard's own code is under Apache-2.0 (`LICENSE`, `NOTICE`), chosen by the owner on 2026-12-26.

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

Repositories under AGPL, GPL, LGPL or an unknown licence are left out
(`excluded_licences` in `configs/data.yaml`), because a model trained on the data will be
published. 5,123 records were dropped for this.

Samples per licence across train, val and test: mit 17074, apache-2.0 9300, bsd-3-clause 7243, bsd-2-clause 1991, mpl-2.0 481, isc 322, unlicense 271, cc0-1.0 105, epl-1.0 57, artistic-2.0 37.

The label audit was done before this filter, on pairs mined the same way.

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
| pyarrow | 26.0.1 | Apache-2.0 |
| numpy | 2.4.6 | BSD-3-Clause and others |
| torch | 2.16.0 (CPU) | BSD-3-Clause and others |
| transformers | 5.27.1 | Apache-2.0 |

| peft | 0.22.0 | Apache-2.0 |
| trl | 1.20.0 | Apache-2.0 |
| datasets | 5.2.0 | Apache-2.0 |
| accelerate | 1.16.0 | Apache-2.0 |
| tokenizers | 0.23.3 | Apache-2.0 |
| onnx / onnxruntime | 1.24.0 / 1.32.0 | Apache-2.0 / MIT |
| mlflow | 3.19.0 | Apache-2.0 |
| bitsandbytes (Kaggle only) | 0.51.0 | MIT; not installed here, so taken from the project's page |
| llama.cpp (conversion, Kaggle only) | v1.2.0, 7b923e60af99 | MIT |

## Actions used in workflows (pinned by commit)
actions/checkout, actions/cache, actions/upload-artifact, actions/download-artifact,
actions/upload-pages-artifact, actions/deploy-pages (all MIT) and astral-sh/setup-uv (MIT).
