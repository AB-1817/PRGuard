"""Find the Python functions that changed between two commits."""

import difflib
import subprocess
from dataclasses import dataclass
from pathlib import Path

import tree_sitter_python
from tree_sitter import Language, Node, Parser

_PYTHON = Language(tree_sitter_python.language())


@dataclass(frozen=True)
class Function:
    qualname: str
    start_line: int  # 1-based, includes decorators
    end_line: int
    code: str
    own_code: str  # code with nested functions collapsed, used to detect changes
    has_syntax_error: bool


@dataclass(frozen=True)
class ChangedFunction:
    file_path: str
    function_name: str
    start_line: int
    end_line: int
    code: str
    changed_lines: tuple[int, ...]  # 1-based file lines in the head version
    is_new: bool
    has_syntax_error: bool


def extract_functions(source: str) -> list[Function]:
    """Return every function and method, including nested ones, in source order."""
    data = source.encode("utf-8")
    lines = source.split("\n")
    found: list[tuple[str, Node, Node]] = []  # qualname, outer node, definition node

    tree = Parser(_PYTHON).parse(data)  # a new one each time: a Parser is not thread-safe
    stack: list[tuple[Node, tuple[str, ...]]] = [(tree.root_node, ())]
    while stack:  # iterative, so deeply nested input cannot exhaust the recursion limit
        node, scope = stack.pop()
        if node.type in ("function_definition", "class_definition"):
            name_node = node.child_by_field_name("name")
            name = name_node.text.decode() if name_node and name_node.text else "<unknown>"
            scope = (*scope, name)
            if node.type == "function_definition":
                parent = node.parent
                outer = parent if parent and parent.type == "decorated_definition" else node
                found.append((".".join(scope), outer, node))
        stack.extend((child, scope) for child in reversed(node.children))

    spans = [(outer.start_point.row, outer.end_point.row) for _, outer, _ in found]
    functions = []
    for (qualname, outer, _), (start, end) in zip(found, spans, strict=True):
        own: list[str] = []
        row = start
        while row <= end:
            nested_end = next(
                (e for s, e in spans if s == row and (s, e) != (start, end) and e <= end), None
            )
            if nested_end is None:
                own.append(lines[row])
                row += 1
            else:
                own.append("<nested function>")
                row = nested_end + 1
        functions.append(
            Function(
                qualname=qualname,
                start_line=start + 1,
                end_line=end + 1,
                code="\n".join(lines[start : end + 1]),
                own_code="\n".join(own),
                has_syntax_error=outer.has_error,
            )
        )
    return functions


def _keyed(functions: list[Function]) -> dict[tuple[str, int], Function]:
    """Key by name and occurrence, so property setters and overloads stay distinct."""
    seen: dict[str, int] = {}
    keyed = {}
    for function in functions:
        index = seen.get(function.qualname, 0)
        seen[function.qualname] = index + 1
        keyed[(function.qualname, index)] = function
    return keyed


def changed_in_source(path: str, old: str | None, new: str) -> list[ChangedFunction]:
    before = _keyed(extract_functions(old)) if old is not None else {}
    changed = []
    for key, function in _keyed(extract_functions(new)).items():
        previous = before.get(key)
        if previous is not None and previous.own_code == function.own_code:
            continue
        old_lines = previous.code.split("\n") if previous else []
        matcher = difflib.SequenceMatcher(None, old_lines, function.code.split("\n"), False)
        lines: set[int] = set()
        for tag, _, _, j1, j2 in matcher.get_opcodes():
            if tag == "delete":  # point at the line that now sits where the text was
                lines.add(min(function.start_line + j1, function.end_line))
            elif tag != "equal":
                lines.update(range(function.start_line + j1, function.start_line + j2))
        changed.append(
            ChangedFunction(
                file_path=path,
                function_name=function.qualname,
                start_line=function.start_line,
                end_line=function.end_line,
                code=function.code,
                changed_lines=tuple(sorted(lines)),
                is_new=previous is None,
                has_syntax_error=function.has_syntax_error,
            )
        )
    return changed


def _git(repo: Path, *args: str) -> str:
    result = subprocess.run(["git", "-C", str(repo), *args], capture_output=True)
    if result.returncode != 0:
        message = result.stderr.decode("utf-8", "replace").strip()
        raise RuntimeError(f"git {args[0]} failed: {message}")
    return result.stdout.decode("utf-8", "replace")


def resolve_commit(repo: Path, revision: str) -> str:
    return _git(repo, "rev-parse", "--verify", "--end-of-options", f"{revision}^{{commit}}").strip()


def _show(repo: Path, sha: str, path: str) -> str:
    return _git(repo, "show", f"{sha}:{path}").replace("\r\n", "\n")


def is_test_path(path: str) -> bool:
    return any(part.startswith("test") or part.endswith("_test.py") for part in path.split("/"))


def list_python_files(repo: Path, sha: str) -> list[tuple[str, int]]:
    """Every regular `.py` file of a commit with its size. Symlinks are left out."""
    found = []
    for entry in _git(repo, "ls-tree", "-r", "-l", "-z", sha).split("\0"):
        if not entry:
            continue
        info, path = entry.split("\t", 1)
        mode, kind, _, size = info.split()
        if kind == "blob" and mode in ("100644", "100755") and path.endswith(".py"):
            found.append((path, int(size)))
    return found


def read_file(repo: Path, sha: str, path: str) -> str:
    return _show(repo, sha, path)


def read_optional_file(repo: Path, revision: str, path: str) -> str | None:
    try:
        return _show(repo, resolve_commit(repo, revision), path)
    except RuntimeError:
        return None


_GENERATED = ("@generated", "do not edit", "autogenerated", "auto-generated")


def is_generated(path: str, source: str) -> bool:
    """Files written by a tool: there is no point reviewing them."""
    if path.endswith(("_pb2.py", "_pb2_grpc.py")):
        return True
    head = "\n".join(source.split("\n")[:5]).lower()
    return any(
        line.lstrip().startswith("#") and any(m in line for m in _GENERATED)
        for line in head.split("\n")
    )


def changed_functions(repo: Path, base: str, head: str) -> list[ChangedFunction]:
    """Changes on `head` since it forked from `base`, which is what a PR shows."""
    head_sha = resolve_commit(repo, head)
    fork = _git(repo, "merge-base", resolve_commit(repo, base), head_sha).strip()
    fields = _git(repo, "diff", "--name-status", "-z", "--find-renames", fork, head_sha).split("\0")

    changed: list[ChangedFunction] = []
    index = 0
    while index < len(fields) and fields[index]:
        status = fields[index][0]
        if status in "RC":
            old_path, new_path, index = fields[index + 1], fields[index + 2], index + 3
        else:
            old_path = new_path = fields[index + 1]
            index += 2
        if status == "D" or not new_path.endswith(".py"):
            continue
        old = None if status == "A" or not old_path.endswith(".py") else _show(repo, fork, old_path)
        new = _show(repo, head_sha, new_path)
        if not is_generated(new_path, new):
            changed.extend(changed_in_source(new_path, old, new))
    return changed
