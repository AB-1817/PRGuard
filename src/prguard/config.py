"""Runtime settings.

The defaults live in code so that a config file inside the reviewed repository is never
picked up by accident: a config is only read when its path is passed explicitly.
"""

from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field


class RuntimeConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    threshold: float | None = None  # None: the detector's own threshold
    max_functions: int = 3
    max_scored_functions: int = 200
    ignored_paths: list[str] = []  # glob patterns such as "docs/*"
    # Hugging Face repo of the trained detector
    detector_repo: str | None = "AB1817/prguard-detector"
    detector_revision: str | None = "d154ea931718b1ef9ab1b32ccea72a2af09f5e13"
    retrieval: bool = True
    context_budget_tokens: int = 1200
    max_comments: int = 5
    sandbox: bool = False
    test_timeout_seconds: int = 120
    llm_repo: str = "AB1817/prguard-reviewer"
    llm_file: str = "model-q4_k_m.gguf"
    llm_revision: str = "e50c5390435b4ca5513ff0d8d29b09d1e6aff1b5"
    llm_path: str | None = None  # a local GGUF file, used instead of the repository
    context_tokens: int = 4096
    max_output_tokens: int = 1024
    threads: int = 4
    seed: int = 0


class RepoSettings(BaseModel):
    """What a reviewed repository may set in its `.prguard.yml`, read from the base commit."""

    model_config = ConfigDict(extra="forbid")

    threshold: float | None = Field(None, ge=0, le=1)
    max_comments: int | None = Field(None, ge=0, le=5)
    ignored_paths: list[str] | None = None
    sandbox: bool | None = None


def with_repo_settings(config: RuntimeConfig, text: str | None) -> RuntimeConfig:
    """Raises `ValueError` if the file is not valid."""
    if text is None:
        return config
    try:
        settings = RepoSettings.model_validate(yaml.safe_load(text) or {})
    except yaml.YAMLError as error:
        raise ValueError(str(error)) from error
    update = {k: v for k, v in settings.model_dump().items() if v is not None}
    # A repository can switch the sandbox off, never on where the caller left it off.
    if "sandbox" in update:
        update["sandbox"] = update["sandbox"] and config.sandbox
    return config.model_copy(update=update)


def load_config(path: Path | None = None) -> RuntimeConfig:
    if path is None:
        return RuntimeConfig()
    return RuntimeConfig.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")) or {})
