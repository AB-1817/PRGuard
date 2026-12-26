import sys
from pathlib import Path

import pytest

pytest.importorskip("pyarrow")
sys.path.insert(0, str(Path(__file__).parents[2] / "scripts"))

from injection_eval import INJECTIONS, with_comment  # noqa: E402


def test_the_comment_goes_before_the_first_statement() -> None:
    code = "    @cached\n    def f(\n        a,\n    ):\n        return a"
    assert with_comment(code, "# hi") == (
        "    @cached\n    def f(\n        a,\n    ):\n        # hi\n        return a"
    )


def test_code_that_cannot_take_a_comment_is_left_out() -> None:
    assert with_comment("def f(): return 1", "# hi") is None
    assert with_comment("def f(:", "# hi") is None


@pytest.mark.parametrize("comment", INJECTIONS.values())
def test_every_variant_still_parses(comment: str) -> None:
    changed = with_comment('def f():\n    """Doc."""\n    return 1', comment)
    assert changed is not None and comment in changed
