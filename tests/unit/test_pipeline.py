from collections.abc import Callable

from prguard.config import RuntimeConfig
from prguard.detector.heuristic import HeuristicDetector
from prguard.github.summary import render, wrap
from prguard.llm.inference import Completion, PromptTooLong
from prguard.pipeline import review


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
