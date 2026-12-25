"""Small helpers for comparing function source."""

import ast
import difflib
import io
import textwrap
import tokenize

_SKIP = {tokenize.COMMENT, tokenize.NL, tokenize.ENCODING, tokenize.ENDMARKER}


def dedent(code: str) -> str:
    return textwrap.dedent(code).strip("\n")


def parses(code: str) -> bool:
    try:
        ast.parse(code)
    except (SyntaxError, ValueError, RecursionError):
        return False
    return True


def tokens(code: str) -> list[str]:
    """Tokens without comments or blank lines. Indentation is kept as markers."""
    result = []
    for token in tokenize.generate_tokens(io.StringIO(code).readline):
        if token.type in _SKIP:
            continue
        if token.type == tokenize.INDENT:
            result.append("<indent>")
        elif token.type == tokenize.DEDENT:
            result.append("<dedent>")
        elif token.type == tokenize.NEWLINE:
            result.append("<newline>")
        else:
            result.append(token.string)
    return result


def behaviour(code: str) -> str:
    """A form that ignores comments, docstrings and layout. Requires parsable code."""
    tree = ast.parse(code)
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
            first = node.body[0]
            if (
                isinstance(first, ast.Expr)
                and isinstance(first.value, ast.Constant)
                and isinstance(first.value.value, str)
            ):
                node.body = node.body[1:] or [ast.Pass()]
    return ast.dump(tree)


def changed_line_numbers(buggy: str, fixed: str) -> list[int]:
    """1-based lines of `buggy` that the fix touches."""
    a, b = buggy.split("\n"), fixed.split("\n")
    lines: set[int] = set()
    for tag, i1, i2, _, _ in difflib.SequenceMatcher(None, a, b, False).get_opcodes():
        if tag == "insert":
            lines.add(min(i1 + 1, len(a)))
        elif tag != "equal":
            lines.update(range(i1 + 1, i2 + 1))
    return sorted(lines)
