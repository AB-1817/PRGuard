"""Runtime settings.

The defaults live in code so that a config file inside the reviewed repository is never
picked up by accident: a config is only read when its path is passed explicitly.
"""

from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict


class RuntimeConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    threshold: float = 0.3
    max_functions: int = 3
    llm_repo: str = "Qwen/Qwen2.5-Coder-1.5B-Instruct-GGUF"
    llm_file: str = "qwen2.5-coder-1.5b-instruct-q4_k_m.gguf"
    llm_revision: str = "f86cb2c1fa58255f8052cc32aeede1b7482d4361"
    context_tokens: int = 4096
    max_output_tokens: int = 1024
    threads: int = 4
    seed: int = 0


def load_config(path: Path | None = None) -> RuntimeConfig:
    if path is None:
        return RuntimeConfig()
    return RuntimeConfig.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")) or {})
