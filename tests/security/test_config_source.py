"""A pull request must not be able to configure its own review."""

import json
from collections.abc import Callable
from pathlib import Path

import pytest

from prguard import cli
from prguard.detector.heuristic import HeuristicDetector
from prguard.llm.inference import Completion

CLEAN = (
    '{"has_bug": false, "bug_type": "none", "line": null, "severity": "low", '
    '"explanation": "", "fixed_function": null}'
)


class FakeLLM:
    version = "fake"

    def __init__(self, config: object) -> None:
        pass

    def complete(self, messages: list[dict[str, str]]) -> Completion:
        return Completion(CLEAN, 1, 1, False)


@pytest.mark.parametrize(("where", "reviewed"), [("head", 1), ("base", 0)])
def test_settings_are_read_from_the_base_commit_only(
    make_repo: Callable, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, where: str, reviewed: int
) -> None:
    monkeypatch.setattr(cli, "LlamaCppLLM", FakeLLM)
    monkeypatch.setattr(cli, "make_detector", lambda *args: HeuristicDetector())
    repo = make_repo()
    settings = {".prguard.yml": "ignored_paths: ['*.py']\n"}
    start = {"m.py": "def f(x):\n    return x\n"}
    base = repo.commit(start | (settings if where == "base" else {}))
    change = {"m.py": "def f(x):\n    return x + 1\n"}
    head = repo.commit(change | (settings if where == "head" else {}))
    output = tmp_path / "review.json"
    cli.main(
        [
            "review",
            "--repo",
            str(repo.path),
            "--base",
            base,
            "--head",
            head,
            "--output",
            str(output),
        ]
    )
    assert len(json.loads(output.read_text())["detector_scores"]) == reviewed
