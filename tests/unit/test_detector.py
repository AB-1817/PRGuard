import pytest

pytest.importorskip("sklearn")

from prguard.detector.encoding import encode  # noqa: E402
from prguard.detector.metrics import (  # noqa: E402
    Row,
    best_threshold,
    calibration_error,
    measure,
    pair_accuracy,
    report,
)


def rows(*items: tuple[int, float, str, str | None]) -> list[Row]:
    return [Row(label, score, source, pair, False) for label, score, source, pair in items]


def test_pair_accuracy_counts_ties_as_half() -> None:
    data = rows(
        (1, 0.9, "mined", "a"), (0, 0.1, "mined", "a"),
        (1, 0.5, "mined", "b"), (0, 0.5, "mined", "b"),
    )  # fmt: skip
    assert pair_accuracy(data) == 0.75


def test_perfect_ranking() -> None:
    data = rows((1, 0.9, "mined", None), (0, 0.1, "mined", None))
    result = measure(data, threshold=0.5, fixed_precision=0.5, bins=10)
    assert result["pr_auc"] == result["roc_auc"] == result["f1"] == 1.0
    assert result["prevalence"] == 0.5


def test_sources_are_never_merged() -> None:
    data = rows((1, 0.9, "mined", None), (0, 0.1, "synthetic", None))
    assert set(report(data, 0.5, 0.5, 10)) == {"mined", "synthetic"}


def test_threshold_and_calibration() -> None:
    assert best_threshold([0, 0, 1, 1], [0.1, 0.2, 0.7, 0.8]) == 0.7
    assert calibration_error([1, 0], [1.0, 0.0], 10) == 0.0
    assert calibration_error([0, 0], [1.0, 1.0], 10) == 1.0


def tokenize(text: str) -> list[int]:
    return [int(word) for word in text.split()]


CODE = "1 1\n2 2\n3 3\n4 4\n5 5"


def test_short_code_is_not_cut() -> None:
    assert encode("1 2", tokenize, [0], [9], 10) == ([0, 1, 2, 9], False)


def test_head_truncation() -> None:
    assert encode(CODE, tokenize, [0], [9], 6) == ([0, 1, 1, 2, 2, 9], True)


def test_window_follows_the_changed_lines() -> None:
    assert encode(CODE, tokenize, [0], [9], 6, [4]) == ([0, 3, 4, 4, 5, 9], True)
    assert encode(CODE, tokenize, [0], [9], 6, [5]) == ([0, 4, 4, 5, 5, 9], True)
