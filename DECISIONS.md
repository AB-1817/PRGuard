# Decisions

| Decision | Alternatives | Reason |
|---|---|---|
| Kaggle primary, Colab backup | Colab primary | Chosen by the owner; stated weekly quota |
| uv with `uv.lock` | pip-tools | Already installed; one lock file for CI and the Action |
| llama-cpp-python 0.3.36 wheel | 0.3.38; llama.cpp binaries; build from source | 0.3.38 crashed with an illegal instruction on the laptop; 0.3.36 runs with AVX2 |
| Official Qwen GGUF, pinned revision | Third-party GGUF | From the model's authors |
| tree-sitter for function extraction | stdlib `ast` | Still extracts functions from files with syntax errors; needed for retrieval later |
| Changed = the function's own text differs from the base version | Map diff hunks to line ranges | Deletions, moves and nested functions are handled without special cases |
| Config defaults in code, file only when passed | Read config from the working directory | The working directory is the untrusted PR checkout |
| `ReviewedFinding` wrapper | Add fields to `Finding` | `Finding` stays exactly what the LLM produces |
