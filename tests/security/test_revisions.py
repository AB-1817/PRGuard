from collections.abc import Callable

import pytest

from prguard.diff.extract import resolve_commit


@pytest.mark.parametrize("bad", ["--upload-pack=x", "-h", "nope", "HEAD; echo x"])
def test_revision_is_never_read_as_an_option(make_repo: Callable, bad: str) -> None:
    repo = make_repo()
    repo.commit({"a.py": "x = 1\n"})
    with pytest.raises(RuntimeError):
        resolve_commit(repo.path, bad)
