"""CPU inference with llama.cpp."""

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from prguard.config import RuntimeConfig
from prguard.llm.prompts import RESPONSE_SCHEMA


class PromptTooLong(Exception):
    pass


@dataclass(frozen=True)
class Completion:
    text: str
    prompt_tokens: int
    completion_tokens: int
    hit_length_limit: bool


class LLM(Protocol):
    version: str

    def complete(self, messages: list[dict[str, str]]) -> Completion: ...


class LlamaCppLLM:
    def __init__(self, config: RuntimeConfig, constrained: bool = True) -> None:
        from llama_cpp import Llama

        if config.llm_path:
            path = config.llm_path
            self.version = f"local:{Path(path).name}"
        else:
            from huggingface_hub import hf_hub_download

            path = hf_hub_download(config.llm_repo, config.llm_file, revision=config.llm_revision)
            self.version = f"{config.llm_repo}@{config.llm_revision}:{config.llm_file}"
        self._config = config
        self._constrained = constrained
        self._llama = Llama(
            model_path=path,
            n_ctx=config.context_tokens,
            n_threads=config.threads,
            n_threads_batch=config.threads,
            seed=config.seed,
            verbose=False,
        )

    def complete(self, messages: list[dict[str, str]]) -> Completion:
        try:
            create: Any = self._llama.create_chat_completion  # loosely typed upstream
            response = create(
                messages=messages,
                response_format=(
                    {"type": "json_object", "schema": RESPONSE_SCHEMA}
                    if self._constrained
                    else None
                ),
                max_tokens=self._config.max_output_tokens,
                temperature=0.0,
            )
        except ValueError as error:
            if "context window" in str(error):
                raise PromptTooLong(str(error)) from error
            raise
        choice = response["choices"][0]
        return Completion(
            text=choice["message"]["content"],
            prompt_tokens=response["usage"]["prompt_tokens"],
            completion_tokens=response["usage"]["completion_tokens"],
            hit_length_limit=choice["finish_reason"] == "length",
        )
