import pytest

pytest.importorskip("libcst")

from prguard.benchmark.cases import build_cases  # noqa: E402
from prguard.benchmark.metrics import by_kind, outcome, summarise  # noqa: E402


def rows() -> list[dict]:
    out = []
    for n in range(40):
        fixed = f"def f{n}(a, b):\n    total = a + b\n    return total"
        common = {"function_name": f"f{n}", "repo_group": f"r{n % 7}", "bug_type": None}
        for source in ("mined", "synthetic"):
            out.append(
                common | {"id": f"{source}{n}", "source": source, "label": 1, "bug_lines": [2],
                          "code": fixed.replace("a + b", "a - b"), "fixed_code": fixed}
            )  # fmt: skip
        out.append(common | {"id": f"c{n}", "source": "clean", "label": 0, "code": fixed})
    return out


def test_cases_are_reproducible_and_each_bug_is_where_it_says() -> None:
    cases = build_cases(rows(), 5, (0, 2), seed=1)
    assert cases == build_cases(rows(), 5, (0, 2), seed=1)
    assert [c["kind"] for c in cases].count("clean") == 5 and len(cases) == 15
    for case in cases:
        assert all(f["base"] != f["head"] for f in case["files"])
        if case["bug"]:
            target = next(f for f in case["files"] if f["path"] == case["bug"]["file"])
            assert "a - b" in target["head"]


def result(*found: tuple[str, int | None]) -> dict:
    return {
        "findings": [
            {"file_path": path, "finding": {"line": line}, "verification_status": "untested"}
            for path, line in found
        ],
        "runtime_seconds": 2.0,
        "metrics": {"llm_calls": 1, "prompt_tokens": 10, "completion_tokens": 5,
                    "peak_memory_mb": 100.0},
    }  # fmt: skip


CASE = {"id": "a", "kind": "real", "repo_group": "r", "bug": {"file": "m.py", "lines": [5]}}


@pytest.mark.parametrize(
    ("found", "caught", "false_positives"),
    [
        ([("m.py", 7)], True, 0),
        ([("m.py", 8)], False, 1),
        ([("m.py", None)], False, 1),
        ([("n.py", 5), ("m.py", 5)], True, 1),
    ],
)
def test_caught_means_right_function_and_near_line(
    found: list, caught: bool, false_positives: int
) -> None:
    scored = outcome(CASE, result(*found), tolerance=2)
    assert (scored["caught"], scored["false_positives"]) == (caught, false_positives)


def test_systems_are_compared_on_the_same_cases() -> None:
    cases = [CASE | {"id": str(n), "repo_group": f"r{n}"} for n in range(10)]
    worse = [outcome(c, result(), 2) for c in cases]
    better = [outcome(c, result(("m.py", 5)), 2) for c in cases]
    summary = summarise({"base": worse, "new": better}, "base", samples=50, seed=1)
    assert summary["new"]["bugs_caught"]["difference"] == 1.0
    assert summary["new"]["bugs_caught"]["difference_ci95"] == [1.0, 1.0]
    assert summary["base"]["comment_precision"]["value"] is None
    with pytest.raises(ValueError):
        summarise({"base": worse, "new": better[:5]}, "base", samples=50, seed=1)


def test_real_injected_and_clean_cases_are_counted_apart() -> None:
    clean = CASE | {"kind": "clean", "bug": None}
    scored = [outcome(CASE, result(("m.py", 5)), 2), outcome(clean, result(("m.py", 5)), 2)]
    counts = by_kind(scored)
    assert (counts["real"]["caught"], counts["real"]["false_positives"]) == (1, 0)
    assert (counts["clean"]["caught"], counts["clean"]["false_positives"]) == (0, 1)
    assert counts["synthetic"]["cases"] == 0
