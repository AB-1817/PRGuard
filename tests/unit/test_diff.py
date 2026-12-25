from collections.abc import Callable

from prguard.diff.extract import changed_functions, extract_functions

BASE = """def first(a):
    return a


def second(b):
    return b
"""


def names(repo, base: str, head: str) -> list[str]:
    return [f.function_name for f in changed_functions(repo.path, base, head)]


def test_only_the_edited_function(make_repo: Callable) -> None:
    repo = make_repo()
    base = repo.commit({"m.py": BASE})
    head = repo.commit({"m.py": BASE.replace("return b", "return b + 1")})
    [found] = changed_functions(repo.path, base, head)
    assert (found.function_name, found.start_line, found.end_line) == ("second", 5, 6)
    assert found.changed_lines == (6,)
    assert not found.is_new


def test_shifted_functions_are_not_changed(make_repo: Callable) -> None:
    repo = make_repo()
    base = repo.commit({"m.py": BASE})
    head = repo.commit({"m.py": "import os\n\n\n" + BASE})
    assert names(repo, base, head) == []


def test_new_and_deleted_files(make_repo: Callable) -> None:
    repo = make_repo()
    base = repo.commit({"old.py": BASE})
    head = repo.commit({"new.py": "def fresh():\n    return 1\n"}, delete=("old.py",))
    [found] = changed_functions(repo.path, base, head)
    assert (found.file_path, found.function_name, found.is_new) == ("new.py", "fresh", True)


def test_renamed_file_reports_only_edits(make_repo: Callable) -> None:
    repo = make_repo()
    base = repo.commit({"a.py": BASE})
    head = repo.commit({"b.py": BASE.replace("return a", "return -a")}, delete=("a.py",))
    assert [(f.file_path, f.function_name) for f in changed_functions(repo.path, base, head)] == [
        ("b.py", "first")
    ]


def test_deleting_a_neighbour_changes_nothing_else(make_repo: Callable) -> None:
    repo = make_repo()
    base = repo.commit({"m.py": BASE})
    head = repo.commit({"m.py": "def first(a):\n    return a\n"})
    assert names(repo, base, head) == []


def test_deleted_line_is_detected(make_repo: Callable) -> None:
    source = "def f(x):\n    if x is None:\n        return 0\n    return x\n"
    repo = make_repo()
    base = repo.commit({"m.py": source})
    head = repo.commit({"m.py": "def f(x):\n    return x\n"})
    [found] = changed_functions(repo.path, base, head)
    assert found.changed_lines == (2,)


def test_nested_change_reports_only_inner(make_repo: Callable) -> None:
    source = "def outer():\n    def inner():\n        return 1\n    return inner\n"
    repo = make_repo()
    base = repo.commit({"m.py": source})
    head = repo.commit({"m.py": source.replace("return 1", "return 2")})
    assert names(repo, base, head) == ["outer.inner"]


def test_methods_async_and_decorators() -> None:
    source = (
        "class A:\n    @property\n    def x(self):\n        return 1\n\n"
        "    async def y(self):\n        return 2\n"
    )
    functions = extract_functions(source)
    assert [f.qualname for f in functions] == ["A.x", "A.y"]
    assert functions[0].code.lstrip().startswith("@property")
    assert functions[0].start_line == 2
    assert functions[1].code.lstrip().startswith("async def")


def test_syntax_error_does_not_lose_other_functions() -> None:
    source = "def good():\n    return 1\n\n\ndef bad(:\n    return (\n"
    functions = extract_functions(source)
    assert functions[0].qualname == "good"
    assert not functions[0].has_syntax_error


def test_only_changes_since_the_branch_point(make_repo: Callable) -> None:
    repo = make_repo()
    repo.commit({"m.py": BASE})
    repo.git("checkout", "-q", "-b", "feature")
    head = repo.commit({"n.py": "def mine():\n    return 1\n"})
    repo.git("checkout", "-q", "main")
    base = repo.commit({"m.py": BASE.replace("return a", "return 0")})
    assert names(repo, base, head) == ["mine"]


def test_non_python_files_are_ignored(make_repo: Callable) -> None:
    repo = make_repo()
    base = repo.commit({"README.md": "a"})
    head = repo.commit({"README.md": "def f(): pass"})
    assert names(repo, base, head) == []
