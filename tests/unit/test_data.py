import random
from collections import Counter
from pathlib import Path

import pytest
import yaml

pytest.importorskip("libcst")

from prguard.data.code import behaviour, changed_line_numbers  # noqa: E402
from prguard.data.dedup import deduplicate  # noqa: E402
from prguard.data.mine import (  # noqa: E402
    DataConfig,
    is_excluded_licence,
    is_excluded_repo,
    looks_like_fix,
    mined_pairs,
)
from prguard.data.mutate import BUG_TYPES, mutate, rewrite_without_bug  # noqa: E402
from prguard.data.split import Groups, split_of  # noqa: E402
from prguard.schemas import BugType, FunctionSample  # noqa: E402

CONFIG = DataConfig.model_validate(
    yaml.safe_load((Path(__file__).parents[2] / "configs" / "data.yaml").read_text())
)

CODE = """def f(items, limit, cache=None):
    # keep this comment
    if cache is None:
        cache = []
    if limit is None:
        return False
    total = 0
    for i in range(len(items)):
        if i < limit and items[i] != 0:
            total = total + merge(items, cache)
    try:
        cache.append(total)
    except ValueError:
        return False
    return total"""


@pytest.mark.parametrize("bug_type", BUG_TYPES)
def test_every_mutator_changes_behaviour_and_keeps_comments(bug_type: BugType) -> None:
    mutant = mutate(CODE, bug_type, random.Random(0))
    assert mutant is not None
    assert behaviour(mutant) != behaviour(CODE)
    assert "# keep this comment" in mutant


def test_mutation_only_touches_the_edited_line() -> None:
    mutant = mutate(CODE, BugType.WRONG_COMPARISON, random.Random(1))
    assert mutant is not None
    assert len(changed_line_numbers(mutant, CODE)) == 1


def test_noop_rewrite_edits_text_only() -> None:
    rewritten = rewrite_without_bug(CODE, random.Random(0))
    assert rewritten is not None and rewritten != CODE


def record(message: str, old: str, new: str, repos: str = "a/proj") -> dict:
    return {
        "commit": "c1", "new_file": "m.py", "old_contents": old, "new_contents": new,
        "message": message, "license": "mit", "repos": repos,
    }  # fmt: skip


OLD = "def f(a):\n    x = a\n    return x - 1\n"


def test_mined_pair() -> None:
    samples = mined_pairs(record("Fix result", OLD, OLD.replace("- 1", "+ 1")), CONFIG, Counter())
    assert [s.label for s in samples] == [1, 0]
    assert samples[0].pair_id == samples[1].pair_id
    assert samples[0].bug_lines == [3]


def test_comment_only_change_is_not_a_bug() -> None:
    new = OLD.replace("x = a", "x = a  # why")
    assert mined_pairs(record("Fix it", OLD, new), CONFIG, Counter()) == []


@pytest.mark.parametrize(
    ("message", "expected"),
    [("Fix crash on empty list", True), ("Fix typo in docs", False), ("Add prefix option", False)],
)
def test_message_filter(message: str, expected: bool) -> None:
    assert looks_like_fix(record(message, "", ""), CONFIG) is expected


def test_forks_of_excluded_projects_are_excluded() -> None:
    assert is_excluded_repo(record("", "", "", "someone/pandas"), {"pandas"})
    assert not is_excluded_repo(record("", "", "", "someone/pandas-stubs"), {"pandas"})


def make(ident: str, code: str, pair: str | None = None) -> FunctionSample:
    return FunctionSample(
        id=ident, repo_group="g", source="clean", file_path="a.py", function_name="f",
        code=code, label=0, pair_id=pair, licence="mit",
    )  # fmt: skip


def test_duplicates_are_removed_between_units_but_not_within_a_pair() -> None:
    body = "\n".join(f"    v{i} = data[{i}] * weight" for i in range(20))
    original = f"def f(data, weight):\n{body}\n    return data"
    kept = deduplicate(
        [
            make("a", original, "p"),
            make("b", original.replace("return data", "return weight"), "p"),
            make("c", original + "  # same tokens"),
            make("d", original.replace("return data", "return None")),
            make("e", "def g():\n    return 1"),
        ],
        0.9,
    )
    assert [s.id for s in kept] == ["a", "b", "e"]


def test_connected_repositories_share_a_split() -> None:
    groups = Groups()
    groups.join(["b/x", "a/x"])
    groups.join(["c/y", "b/x"])
    assert groups.find("c/y") == groups.find("a/x")
    assert split_of(groups.find("c/y"), 13) == split_of(groups.find("a/x"), 13)


def test_split_shares_are_roughly_80_10_10() -> None:
    shares = Counter(split_of(f"r{i}", 13) for i in range(5000))
    assert 0.77 < shares["train"] / 5000 < 0.83


def test_rewrite_that_cannot_be_built_is_discarded() -> None:
    # Mirroring `(x) > 0` would give `if0 < (x)`, which libcst refuses to build.
    assert rewrite_without_bug("def f(x):\n    if(x) > 0:\n        pass", random.Random(0)) is None


def test_code_libcst_cannot_read_is_skipped() -> None:
    code = "def f(a):\n    return.5\n"  # valid Python that libcst rejects
    rng = random.Random(0)
    assert mutate(code, BugType.WRONG_RETURN_VALUE, rng) is None
    assert rewrite_without_bug(code, rng) is None


def test_copyleft_and_unknown_licences_are_excluded() -> None:
    config = DataConfig.model_validate(yaml.safe_load(Path("configs/data.yaml").read_text()))
    for licence in ("agpl-3.0", "lgpl-2.1", "gpl-3.0", "unknown", ""):
        assert is_excluded_licence({"license": licence}, config), licence
    for licence in ("mit", "apache-2.0", "bsd-3-clause", "mpl-2.0"):
        assert not is_excluded_licence({"license": licence}, config), licence
