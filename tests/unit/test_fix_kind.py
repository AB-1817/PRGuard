import pytest

from prguard.data.fix_kind import fix_kind


@pytest.mark.parametrize(
    ("buggy", "fixed", "kind"),
    [
        ("def f(a):\n    return a > 1", "def f(a):\n    return a >= 1", "self_contained"),
        ("def f(a):\n    return a", "def f(a):\n    b = a or 0\n    return b", "self_contained"),
        ("def f(a):\n    return a", "def f(a):\n    return len(a.strip())", "self_contained"),
        ("def f(a):\n    return a", "def f(a):\n    return a.slug", "outside_names"),
        ("def f(a):\n    return a", "def f(a):\n    return clean(a)", "outside_names"),
        ("def f(a):\n    log('x', a)", "def f(a):\n    log('y', a)", "text_only"),
    ],
)
def test_kinds(buggy: str, fixed: str, kind: str) -> None:
    assert fix_kind(buggy, fixed) == kind
