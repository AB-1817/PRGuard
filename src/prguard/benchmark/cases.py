"""Build PR-style cases from held-out functions.

A case is a base and a head version of some files. In a `real` case the head brings back a bug
that a commit fixed; in a `synthetic` case it brings in an injected one. Every case may also hold
harmless changes, so that a system has something to choose between.
"""

import random
from collections.abc import Sequence
from typing import Any

from prguard.data.code import changed_line_numbers
from prguard.data.mutate import rewrite_without_bug

Row = dict[str, Any]
Case = dict[str, Any]
KINDS = ("real", "synthetic", "clean")


def harmless_change(code: str, rng: random.Random) -> str | None:
    changed = rewrite_without_bug(code, rng)
    return changed if changed and changed != code else None


def build_cases(
    rows: Sequence[Row], per_kind: int, extra: tuple[int, int], seed: int
) -> list[Case]:
    """`rows` must come from the test split, whose repositories training never saw."""
    rng = random.Random(seed)
    ordered = sorted(rows, key=lambda r: r["id"])
    buggy = {
        "real": [r for r in ordered if r["source"] == "mined" and r["label"] == 1],
        "synthetic": [r for r in ordered if r["source"] == "synthetic" and r["label"] == 1],
    }
    clean = [r for r in ordered if r["source"] == "clean"]
    rng.shuffle(clean)
    spare = iter(clean)

    def harmless() -> dict[str, Any]:
        for row in spare:
            changed = harmless_change(row["code"], rng)
            if changed:
                return {
                    "base": row["code"],
                    "head": changed,
                    "name": row["function_name"],
                    "repo_group": row["repo_group"],
                }
        raise ValueError("not enough clean functions")

    cases: list[Case] = []
    for kind in KINDS:
        chosen: list[Row] = []
        if kind != "clean":
            chosen = rng.sample(buggy[kind], min(per_kind, len(buggy[kind])))
        for number in range(per_kind if kind == "clean" else len(chosen)):
            functions = [harmless() for _ in range(rng.randint(*extra))]
            bug = None
            if kind == "clean":
                functions = functions or [harmless()]
                repo_group = functions[0]["repo_group"]
            else:
                row = chosen[number]
                repo_group = row["repo_group"]
                target = {
                    "base": row["fixed_code"],
                    "head": row["code"],
                    "name": row["function_name"],
                    "repo_group": repo_group,
                }
                position = rng.randint(0, len(functions))
                functions.insert(position, target)
                bug = {
                    "file": f"module_{position}.py",
                    "lines": row["bug_lines"]
                    or changed_line_numbers(row["code"], row["fixed_code"]),
                    "type": row["bug_type"],
                }
            cases.append(
                {
                    "id": f"{kind}-{number:03d}",
                    "kind": kind,
                    "repo_group": repo_group,
                    "files": [
                        {"path": f"module_{n}.py", "base": f["base"], "head": f["head"]}
                        for n, f in enumerate(functions)
                    ],
                    "bug": bug,
                }
            )
    return cases
