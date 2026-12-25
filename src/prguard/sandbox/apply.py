"""Put the model's corrected function back into its file."""

import ast
import textwrap


class DoesNotApply(Exception):
    pass


def _first_definition(code: str) -> ast.FunctionDef | ast.AsyncFunctionDef:
    try:
        body = ast.parse(code).body
    except (SyntaxError, ValueError, RecursionError) as error:
        raise DoesNotApply(f"the fix does not parse: {error}") from error
    if len(body) != 1 or not isinstance(body[0], ast.FunctionDef | ast.AsyncFunctionDef):
        raise DoesNotApply("the fix is not exactly one function")
    return body[0]


def apply_fix(source: str, start_line: int, end_line: int, fixed_function: str) -> str:
    """Return the file with lines `start_line..end_line` replaced by the fixed function.

    The fix must be one function with the same name and the same decorators, so that a reply
    cannot add other code to the file.
    """
    lines = source.split("\n")
    original = "\n".join(lines[start_line - 1 : end_line])
    first = lines[start_line - 1]
    indent = first[: len(first) - len(first.lstrip())]

    before = _first_definition(textwrap.dedent(original))
    fixed = textwrap.dedent(fixed_function).strip("\n")
    after = _first_definition(fixed)
    if after.name != before.name:
        raise DoesNotApply(f"the fix renames {before.name} to {after.name}")
    if [ast.dump(d) for d in after.decorator_list] != [ast.dump(d) for d in before.decorator_list]:
        raise DoesNotApply("the fix changes the decorators")

    lines[start_line - 1 : end_line] = textwrap.indent(fixed, indent).split("\n")
    patched = "\n".join(lines)
    try:
        ast.parse(patched)
    except (SyntaxError, ValueError, RecursionError) as error:
        raise DoesNotApply(f"the file does not parse with the fix: {error}") from error
    return patched
