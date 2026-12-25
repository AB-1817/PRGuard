"""End-to-end review: diff, detector, LLM."""

import time
from collections.abc import Callable
from pathlib import Path

import psutil
from pydantic import ValidationError

from prguard.config import RuntimeConfig
from prguard.detector.base import Detector
from prguard.diff.extract import changed_functions, resolve_commit
from prguard.llm.inference import LLM, PromptTooLong
from prguard.llm.prompts import build_messages, parse_finding
from prguard.schemas import (
    DetectorScore,
    ReviewedFinding,
    ReviewResult,
    RunMetrics,
    VerificationStatus,
)


def peak_memory_mb() -> float:
    info = psutil.Process().memory_info()
    peak = getattr(info, "peak_wset", None)  # Windows
    if peak is None:
        import resource

        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024  # type: ignore[attr-defined,unused-ignore]
    return round(float(peak) / 2**20, 1)


def review(
    repo: Path,
    base: str,
    head: str,
    config: RuntimeConfig,
    detector: Detector,
    load_llm: Callable[[], LLM],
    pr_number: int | None = None,
) -> ReviewResult:
    """Review the changes. The model is loaded only if some function needs it."""
    started = time.perf_counter()
    head_sha = resolve_commit(repo, head)
    functions = changed_functions(repo, base, head_sha)
    scores = detector.score(functions)

    ranked = sorted(zip(functions, scores, strict=True), key=lambda pair: -pair[1])
    above = [pair for pair in ranked if pair[1] >= config.threshold]
    selected = above[: config.max_functions]
    chosen = {id(function) for function, _ in selected}

    metrics = RunMetrics()
    findings: list[ReviewedFinding] = []
    errors: list[str] = []
    truncated = len(above) > len(selected)
    model_versions = {"detector": detector.version}

    llm: LLM | None = None
    if selected:
        load_started = time.perf_counter()
        llm = load_llm()
        metrics.model_load_seconds = round(time.perf_counter() - load_started, 2)
        model_versions["llm"] = llm.version

    for function, score in selected:
        assert llm is not None
        where = f"{function.file_path}:{function.function_name}"
        call_started = time.perf_counter()
        try:
            completion = llm.complete(build_messages(function.code))
        except PromptTooLong:
            errors.append(f"{where}: skipped, too long for the model context")
            truncated = True
            continue
        finally:
            metrics.llm_seconds += time.perf_counter() - call_started
        metrics.llm_calls += 1
        metrics.prompt_tokens += completion.prompt_tokens
        metrics.completion_tokens += completion.completion_tokens
        try:
            finding = parse_finding(completion.text, function.code)
        except ValidationError:
            reason = "output limit reached" if completion.hit_length_limit else "invalid JSON"
            errors.append(f"{where}: no result, {reason}")
            truncated = truncated or completion.hit_length_limit
            continue
        if finding.has_bug:
            findings.append(
                ReviewedFinding(
                    file_path=function.file_path,
                    function_name=function.function_name,
                    start_line=function.start_line,
                    end_line=function.end_line,
                    detector_score=score,
                    finding=finding,
                )
            )

    metrics.llm_seconds = round(metrics.llm_seconds, 2)
    metrics.peak_memory_mb = peak_memory_mb()
    return ReviewResult(
        pr_number=pr_number,
        head_sha=head_sha,
        findings=findings,
        detector_scores=[
            DetectorScore(
                file_path=f.file_path,
                function_name=f.function_name,
                score=round(s, 4),
                selected=id(f) in chosen,
            )
            for f, s in ranked
        ],
        verification_status=VerificationStatus.UNTESTED,
        runtime_seconds=round(time.perf_counter() - started, 2),
        model_versions=model_versions,
        truncated=truncated,
        errors=errors,
        metrics=metrics,
    )
