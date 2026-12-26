"""A rough guess at whether a bug can be seen in the function alone.

The detector sees one function and nothing else. A fix that brings in a name the function never
used usually rests on knowledge from elsewhere in the project.
"""

import ast
import builtins
from typing import Literal

FixKind = Literal["text_only", "outside_names", "self_contained"]

KNOWN = set(dir(builtins))
for _type in (str, bytes, list, dict, set, tuple):
    KNOWN |= set(dir(_type))


class _BlankStrings(ast.NodeTransformer):
    def visit_Constant(self, node: ast.Constant) -> ast.Constant:
        return ast.Constant("") if isinstance(node.value, str) else node


def _names(tree: ast.AST) -> set[str]:
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            found.add(node.id)
        elif isinstance(node, ast.Attribute):
            found.add(node.attr)
        elif isinstance(node, ast.arg | ast.keyword) and node.arg:
            found.add(node.arg)
    return found


def fix_kind(buggy: str, fixed: str) -> FixKind:
    """Both must parse, without outer indentation."""
    before, after = ast.parse(buggy), ast.parse(fixed)
    assigned = {
        n.id for n in ast.walk(after) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)
    }
    if _names(after) - _names(before) - assigned - KNOWN:
        return "outside_names"
    if ast.dump(_BlankStrings().visit(before)) == ast.dump(_BlankStrings().visit(after)):
        return "text_only"
    return "self_contained"
