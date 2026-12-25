"""End-to-end review: diff, detector, retrieval, LLM, sandbox."""

import time
from collections.abc import Callable
from fnmatch import fnmatch
from pathlib import Path
from typing import Protocol

import psutil
from pydantic import ValidationError

from prguard.config import RuntimeConfig
from prguard.detector.base import Detector
from prguard.diff.extract import ChangedFunction, changed_functions, resolve_commit
from prguard.llm.inference import LLM, Completion, PromptTooLong
from prguard.llm.prompts import build_messages, build_repair_messages, parse_finding
from prguard.retrieval.context import build_context, index_commit
from prguard.sandbox.verify import Verification
from prguard.schemas import (
    DetectorScore,
    Finding,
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


class Checker(Protocol):
    def verify(self, function: ChangedFunction, fixed_function: str) -> Verification: ...


# The overall status of a review is the weakest one among its findings.
_WEAKEST_FIRST = [
    VerificationStatus.FAILED,
    VerificationStatus.UNTESTED,
    VerificationStatus.TESTS_PASS,
    VerificationStatus.VERIFIED,
]


def _repair(
    ask: Callable[[list[dict[str, str]]], Completion],
    messages: list[dict[str, str]],
    reply: str,
    failure: Verification,
    code: str,
) -> Finding | None:
    """The one retry, with the test error. Anything going wrong means no second fix."""
    try:
        completion = ask(build_repair_messages(messages, reply, failure.log or failure.reason))
        finding = parse_finding(completion.text, code)
    except (PromptTooLong, ValidationError):
        return None
    return finding if finding.has_bug else None


def review(
    repo: Path,
    base: str,
    head: str,
    config: RuntimeConfig,
    detector: Detector,
    load_llm: Callable[[], LLM],
    pr_number: int | None = None,
    checker: Checker | None = None,
    marker_for: Callable[[str], str] = lambda code: "",  # "" means a new random one
) -> ReviewResult:
    """Review the changes. The model is loaded only if some function needs it."""
    started = time.perf_counter()
    head_sha = resolve_commit(repo, head)
    changed = [
        f
        for f in changed_functions(repo, base, head_sha)
        if not any(fnmatch(f.file_path, pattern) for pattern in config.ignored_paths)
    ]
    functions = changed[: config.max_scored_functions]
    scores = detector.score(functions)

    ranked = sorted(zip(functions, scores, strict=True), key=lambda pair: -pair[1])
    threshold = detector.threshold if config.threshold is None else config.threshold
    above = [pair for pair in ranked if pair[1] >= threshold]
    selected = above[: config.max_functions]
    chosen = {id(function) for function, _ in selected}

    metrics = RunMetrics()
    findings: list[ReviewedFinding] = []
    errors: list[str] = []
    truncated = len(above) > len(selected) or len(changed) > len(functions)
    model_versions = {"detector": detector.version}

    llm: LLM | None = None
    index = None
    if selected:
        load_started = time.perf_counter()
        llm = load_llm()
        metrics.model_load_seconds = round(time.perf_counter() - load_started, 2)
        model_versions["llm"] = llm.version
        if config.retrieval:
            index = index_commit(repo, head_sha)

    def ask(messages: list[dict[str, str]]) -> Completion:
        assert llm is not None
        started_call = time.perf_counter()
        try:
            completion = llm.complete(messages)
        finally:
            metrics.llm_seconds += time.perf_counter() - started_call
        metrics.llm_calls += 1
        metrics.prompt_tokens += completion.prompt_tokens
        metrics.completion_tokens += completion.completion_tokens
        return completion

    for function, score in selected:
        where = f"{function.file_path}:{function.function_name}"
        context = ""
        if index is not None:
            context = build_context(
                index, function.file_path, function.function_name, config.context_budget_tokens
            ).text
        messages = build_messages(function.code, context, marker_for(function.code))
        try:
            try:
                completion = ask(messages)
            except PromptTooLong:
                if not context:
                    raise
                # Try again without the context.
                messages = build_messages(function.code, marker=marker_for(function.code))
                completion = ask(messages)
        except PromptTooLong:
            errors.append(f"{where}: skipped, too long for the model context")
            truncated = True
            continue
        try:
            finding = parse_finding(completion.text, function.code)
        except ValidationError:
            reason = "output limit reached" if completion.hit_length_limit else "invalid JSON"
            errors.append(f"{where}: no result, {reason}")
            truncated = truncated or completion.hit_length_limit
            continue
        if not finding.has_bug:
            continue

        outcome: Verification | None = None
        repaired = False
        if checker is not None and finding.fixed_function:
            outcome = checker.verify(function, finding.fixed_function)
            if outcome.log:  # it broke something, did not apply, or left tests failing
                second = _repair(ask, messages, completion.text, outcome, function.code)
                if second is not None and second.fixed_function:
                    again = checker.verify(function, second.fixed_function)
                    if again.status in (
                        VerificationStatus.VERIFIED,
                        VerificationStatus.TESTS_PASS,
                    ):
                        finding, outcome, repaired = second, again, True
        findings.append(
            ReviewedFinding(
                file_path=function.file_path,
                function_name=function.function_name,
                start_line=function.start_line,
                end_line=function.end_line,
                detector_score=score,
                finding=finding,
                verification_status=outcome.status if outcome else VerificationStatus.UNTESTED,
                verification_reason=outcome.reason if outcome else "",
                original_function=function.code,
                repaired=repaired,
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
        verification_status=min(
            (f.verification_status for f in findings),
            key=_WEAKEST_FIRST.index,
            default=VerificationStatus.UNTESTED,
        ),
        runtime_seconds=round(time.perf_counter() - started, 2),
        model_versions=model_versions,
        truncated=truncated,
        errors=errors,
        metrics=metrics,
    )
