from collections.abc import Callable

import pytest

from prguard.config import RuntimeConfig, with_repo_settings
from prguard.detector.heuristic import HeuristicDetector
from prguard.github.summary import render, wrap
from prguard.llm.inference import Completion, PromptTooLong
from prguard.pipeline import review
from prguard.sandbox.verify import Verification
from prguard.schemas import VerificationStatus


class FakeLLM:
    version = "fake"

    def __init__(self, reply: str, too_long: bool = False) -> None:
        self.reply, self.too_long, self.calls = reply, too_long, 0

    def complete(self, messages: list[dict[str, str]]) -> Completion:
        self.calls += 1
        if self.too_long:
            raise PromptTooLong
        return Completion(self.reply, 10, 5, False)


BUG = (
    '{"has_bug": true, "bug_type": "wrong_return_value", "line": 2, "severity": "high", '
    '"explanation": "@someone <img src=x> ``` [link](http://x)", '
    '"fixed_function": "def f0():\\n    return 0"}'
)


def source(value: int) -> str:
    return "\n\n".join(f"def f{i}():\n    return {value}\n" for i in range(5))


def run(make_repo: Callable, llm: FakeLLM, **config: object):
    repo = make_repo()
    base = repo.commit({"m.py": source(1)})
    head = repo.commit({"m.py": source(2)})
    return review(
        repo.path, base, head, RuntimeConfig(**config), HeuristicDetector(), lambda: llm, 7
    )


def test_caps_functions_and_marks_partial(make_repo: Callable) -> None:
    llm = FakeLLM(BUG)
    result = run(make_repo, llm)
    assert llm.calls == 3 and len(result.findings) == 3
    assert result.truncated and result.pr_number == 7
    assert sum(score.selected for score in result.detector_scores) == 3


def test_model_is_not_loaded_below_threshold(make_repo: Callable) -> None:
    def fail() -> FakeLLM:
        raise AssertionError("loaded")

    repo = make_repo()
    base = repo.commit({"m.py": source(1)})
    head = repo.commit({"m.py": source(2)})
    result = review(repo.path, base, head, RuntimeConfig(threshold=0.99), HeuristicDetector(), fail)
    assert result.findings == [] and not result.truncated


def test_bad_output_is_recorded_not_raised(make_repo: Callable) -> None:
    result = run(make_repo, FakeLLM("not json"))
    assert result.findings == [] and len(result.errors) == 3


def test_oversized_function_is_skipped(make_repo: Callable) -> None:
    result = run(make_repo, FakeLLM(BUG, too_long=True))
    assert result.truncated and result.metrics.llm_calls == 0


def test_model_text_stays_inside_code_fences(make_repo: Callable) -> None:
    text = render(run(make_repo, FakeLLM(BUG), max_functions=1))
    assert "````\n@someone <img src=x> ``` [link](http://x)\n````" in text


def test_wrap_keeps_every_word_and_limits_line_length() -> None:
    text = "word " * 100 + "\nsecond paragraph"
    wrapped = wrap(text)
    assert max(len(line) for line in wrapped.splitlines()) <= 90
    assert wrapped.split() == text.split()


class Checker:
    def __init__(self, *statuses: str) -> None:
        self.statuses, self.seen = list(statuses), []

    def verify(self, function: object, fixed_function: str) -> Verification:
        self.seen.append(fixed_function)
        return Verification(VerificationStatus(self.statuses.pop(0)), "because", "log")


def review_one(make_repo: Callable, llm: FakeLLM, checker: Checker, **config: object):
    repo = make_repo()
    base = repo.commit({"m.py": "def f0():\n    return 1\n"})
    head = repo.commit({"m.py": "def f0():\n    return 2\n"})
    settings = RuntimeConfig(**config)
    return review(
        repo.path, base, head, settings, HeuristicDetector(), lambda: llm, checker=checker
    )


def test_a_failed_fix_gets_exactly_one_repair(make_repo: Callable) -> None:
    llm, checker = FakeLLM(BUG), Checker("failed", "verified")
    result = review_one(make_repo, llm, checker)
    assert llm.calls == 2 and len(checker.seen) == 2
    assert result.findings[0].repaired
    assert result.verification_status == VerificationStatus.VERIFIED


def test_a_repair_that_also_fails_is_reported_as_failed(make_repo: Callable) -> None:
    llm, checker = FakeLLM(BUG), Checker("failed", "failed")
    result = review_one(make_repo, llm, checker)
    assert llm.calls == 2 and not result.findings[0].repaired
    assert result.verification_status == VerificationStatus.FAILED


def test_ignored_paths_are_not_reviewed(make_repo: Callable) -> None:
    llm = FakeLLM(BUG)
    result = review_one(make_repo, llm, Checker(), ignored_paths=["*.py"])
    assert llm.calls == 0 and result.detector_scores == []


def test_a_repository_cannot_change_the_model_or_switch_the_sandbox_on() -> None:
    config = RuntimeConfig()
    assert with_repo_settings(config, "sandbox: true").sandbox is False
    assert with_repo_settings(config, "max_comments: 2").max_comments == 2
    for bad in ("llm_repo: evil/model", "max_comments: 500", ": :"):
        with pytest.raises(ValueError):
            with_repo_settings(config, bad)
