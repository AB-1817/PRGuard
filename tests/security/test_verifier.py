"""The two stages together on a small repository with one bug and a test that shows it.

Needs Docker, and network access for the build stage.
"""

from collections.abc import Callable
from pathlib import Path

from test_sandbox import pytestmark  # noqa: F401  (same skip condition)

from prguard.diff.extract import changed_in_source
from prguard.sandbox.docker import Limits
from prguard.sandbox.verify import Verifier
from prguard.schemas import VerificationStatus as Status

BUGGY = "def total(values):\n    return sum(values[1:])\n"
TEST = "from calc import total\n\ndef test_total():\n    assert total([1, 2, 3]) == 6\n"


def test_each_fix_gets_the_right_status(make_repo: Callable, tmp_path: Path) -> None:
    repo = make_repo()
    sha = repo.commit({"calc.py": BUGGY, "test_calc.py": TEST})
    [function] = changed_in_source("calc.py", None, BUGGY)

    def fix(body: str) -> str:
        return f"def total(values):\n{body}"

    with Verifier(repo.path, sha, Limits(seconds=30)) as verifier:
        results = {
            name: verifier.verify(function, fix(body)).status
            for name, body in {
                "right": "    return sum(values)",
                "wrong": "    return sum(values[2:])",
                "loops": "    while True:\n        pass",
                "online": "    import socket\n    socket.create_connection(('1.1.1.1', 53))\n"
                "    return sum(values)",
            }.items()
        }
    assert results == {
        "right": Status.VERIFIED,
        "wrong": Status.UNTESTED,  # the failing test still fails; nothing that passed broke
        "loops": Status.FAILED,
        "online": Status.UNTESTED,
    }
    assert (repo.path / "calc.py").read_text() == BUGGY  # the repository itself is untouched
