"""Choose related code for one function, within a token budget.

Order: direct callees, direct callers, the enclosing class, relevant imports, related tests.
Every item goes in whole or not at all.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from prguard.data.mine import is_test_path
from prguard.diff.extract import list_python_files, read_file
from prguard.retrieval.index import Index

MAX_FILES = 2000
MAX_FILE_BYTES = 200_000

CountTokens = Callable[[str], int]


def estimate_tokens(text: str) -> int:
    """About four characters per token for code. Used to limit size, not to report it."""
    return len(text) // 4 + 1


@dataclass(frozen=True)
class Context:
    text: str
    items: tuple[str, ...]  # "kind path:name" of what was included
    skipped: tuple[str, ...]  # did not fit the budget
    unresolved: tuple[str, ...]  # calls that could not be linked to a definition


def index_commit(repo: Path, sha: str) -> Index:
    sources: dict[str, str] = {}
    for path, size in list_python_files(repo, sha):
        if size <= MAX_FILE_BYTES and len(sources) < MAX_FILES:
            sources[path] = read_file(repo, sha, path)
    return Index(sources)


def build_context(
    index: Index,
    path: str,
    qualname: str,
    budget: int,
    count: CountTokens = estimate_tokens,
) -> Context:
    module = index.modules.get(path)
    target = module.functions.get(qualname) if module else None
    if module is None or target is None:
        return Context("", (), (), ())

    candidates: list[tuple[str, str]] = []  # label, code
    unresolved = []
    seen = {target.key}
    for call in target.calls:
        callee = index.resolve(target, call)
        if callee is None:
            unresolved.append(f"{call.owner}.{call.name}" if call.owner else call.name)
        elif callee.key not in seen:
            seen.add(callee.key)
            candidates.append((f"callee {callee.path}:{callee.qualname}", callee.code))

    callers = index.callers(target)
    for caller in callers:
        if not is_test_path(caller.path) and caller.key not in seen:
            seen.add(caller.key)
            candidates.append((f"caller {caller.path}:{caller.qualname}", caller.code))

    if target.class_name and target.class_name in module.classes:
        header = module.classes[target.class_name].header
        candidates.append((f"class {path}:{target.class_name}", header))

    used = set(re.findall(r"\w+", target.code))
    lines = [line for name, line in module.import_lines.items() if name.split(".")[0] in used]
    if lines:
        candidates.append((f"imports {path}", "\n".join(dict.fromkeys(lines))))

    for caller in callers:
        if is_test_path(caller.path) and caller.key not in seen:
            seen.add(caller.key)
            candidates.append((f"test {caller.path}:{caller.qualname}", caller.code))

    parts, items, skipped = [], [], []
    left = budget
    for label, code in candidates:
        block = f"# {label}\n{code}"
        cost = count(block)
        if cost <= left:
            left -= cost
            parts.append(block)
            items.append(label)
        else:
            skipped.append(label)
    return Context("\n\n".join(parts), tuple(items), tuple(skipped), tuple(unresolved))
