"""Inject bugs, and behaviour-preserving rewrites, without reformatting the code.

libcst keeps comments and layout, so a mutant differs from its source only where it was edited.
"""

import random
from collections.abc import Callable
from typing import Any

import libcst as cst
from libcst import matchers as m

from prguard.data.code import parses
from prguard.schemas import BugType

Rewrite = Callable[[Any], Any]  # returns a replacement node, or None if it does not apply

_COMPARISONS: dict[type, type] = {
    cst.LessThan: cst.LessThanEqual,
    cst.LessThanEqual: cst.LessThan,
    cst.GreaterThan: cst.GreaterThanEqual,
    cst.GreaterThanEqual: cst.GreaterThan,
    cst.Equal: cst.NotEqual,
    cst.NotEqual: cst.Equal,
}


class _ApplyNth(cst.CSTTransformer):
    def __init__(self, rewrite: Rewrite, target: int) -> None:
        super().__init__()
        self.rewrite, self.target, self.seen = rewrite, target, 0

    def on_leave(self, original_node: Any, updated_node: Any) -> Any:
        replacement = self.rewrite(updated_node)
        if replacement is None:
            return updated_node
        self.seen += 1
        return replacement if self.seen - 1 == self.target else updated_node


def _apply_random(module: cst.Module, rewrite: Rewrite, rng: random.Random) -> str | None:
    counter = _ApplyNth(rewrite, -1)
    module.visit(counter)
    if not counter.seen:
        return None
    return module.visit(_ApplyNth(rewrite, rng.randrange(counter.seen))).code


def _wrong_comparison(node: Any) -> Any:
    if isinstance(node, cst.ComparisonTarget) and type(node.operator) in _COMPARISONS:
        operator: Any = node.operator
        new = _COMPARISONS[type(operator)](
            whitespace_before=operator.whitespace_before,
            whitespace_after=operator.whitespace_after,
        )
        return node.with_changes(operator=new)
    return None


def _off_by_one(node: Any) -> Any:
    one = m.Integer(value="1")
    if m.matches(node, m.BinaryOperation(operator=m.Add() | m.Subtract(), right=one)):
        return node.left.with_changes(lpar=node.lpar, rpar=node.rpar)
    if m.matches(node, m.Call(func=m.Name("range"), args=[m.Arg()])):
        value = node.args[0].value
        if not isinstance(value, cst.Integer | cst.BinaryOperation):
            wider = cst.BinaryOperation(value, cst.Subtract(), cst.Integer("1"))
            return node.with_changes(args=[node.args[0].with_changes(value=wider)])
    return None


def _wrong_boolean(node: Any) -> Any:
    if isinstance(node, cst.BooleanOperation):
        operator = node.operator
        new = cst.Or if isinstance(operator, cst.And) else cst.And
        return node.with_changes(
            operator=new(
                whitespace_before=operator.whitespace_before,
                whitespace_after=operator.whitespace_after,
            )
        )
    if isinstance(node, cst.UnaryOperation) and isinstance(node.operator, cst.Not):
        return node.expression
    return None


def _missing_none_check(node: Any) -> Any:
    is_none = m.Comparison(
        comparisons=[m.ComparisonTarget(operator=m.Is(), comparator=m.Name("None"))]
    )
    if isinstance(node, cst.If) and node.orelse is None and m.matches(node.test, is_none):
        return cst.RemoveFromParent()
    return None


def _swapped_arguments(node: Any) -> Any:
    if not isinstance(node, cst.Call):
        return None
    args = list(node.args)
    for i in range(len(args) - 1):
        a, b = args[i], args[i + 1]
        if a.keyword or b.keyword or a.star or b.star or a.value.deep_equals(b.value):
            continue
        if isinstance(a.value, cst.Name) and isinstance(b.value, cst.Name):
            args[i], args[i + 1] = a.with_changes(value=b.value), b.with_changes(value=a.value)
            return node.with_changes(args=args)
    return None


def _removed_exception_handling(node: Any) -> Any:
    if (
        isinstance(node, cst.Try)
        and node.orelse is None
        and node.finalbody is None
        and isinstance(node.body, cst.IndentedBlock)
    ):
        return cst.FlattenSentinel(node.body.body)
    return None


def _wrong_return(node: Any) -> Any:
    if not isinstance(node, cst.Return) or node.value is None:
        return None
    value = node.value
    if m.matches(value, m.Name("True") | m.Name("False")):
        assert isinstance(value, cst.Name)
        return node.with_changes(value=cst.Name("False" if value.value == "True" else "True"))
    if m.matches(value, m.Name("None")):
        return None
    return node.with_changes(value=cst.Name("None"))


def _mutable_default(node: Any) -> Any:
    """Turn the safe `x=None` / `if x is None: x = []` idiom back into `x=[]`."""
    if not isinstance(node, cst.FunctionDef) or not isinstance(node.body, cst.IndentedBlock):
        return None
    for position, statement in enumerate(node.body.body):
        for index, param in enumerate(node.params.params):
            if param.default is None or not m.matches(param.default, m.Name("None")):
                continue
            name = param.name.value
            guard = m.If(
                test=m.Comparison(
                    left=m.Name(name),
                    comparisons=[m.ComparisonTarget(operator=m.Is(), comparator=m.Name("None"))],
                ),
                body=m.IndentedBlock(
                    body=[
                        m.SimpleStatementLine(
                            body=[
                                m.Assign(
                                    targets=[m.AssignTarget(target=m.Name(name))],
                                    value=m.List(elements=[]) | m.Dict(elements=[]),
                                )
                            ]
                        )
                    ]
                ),
                orelse=None,
            )
            if m.matches(statement, guard):
                assert isinstance(statement, cst.If)
                line = statement.body.body[0]
                assert isinstance(line, cst.SimpleStatementLine)
                assign = line.body[0]
                assert isinstance(assign, cst.Assign)
                params = list(node.params.params)
                params[index] = param.with_changes(default=assign.value)
                body: list[Any] = [s for i, s in enumerate(node.body.body) if i != position]
                if position < len(body):  # keep any comment written above the guard
                    comments = [*statement.leading_lines, *body[position].leading_lines]
                    body[position] = body[position].with_changes(leading_lines=comments)
                return node.with_changes(
                    params=node.params.with_changes(params=params),
                    body=node.body.with_changes(body=body),
                )
    return None


def _local_names(module: cst.Module) -> list[str]:
    found = [n.name.value for n in m.findall(module, m.Param()) if isinstance(n, cst.Param)]
    for target in m.findall(module, m.AssignTarget(target=m.Name())):
        assert isinstance(target, cst.AssignTarget) and isinstance(target.target, cst.Name)
        found.append(target.target.value)
    return sorted(set(found) - {"self", "cls"})


def _wrong_variable(names: list[str], rng: random.Random) -> Rewrite:
    def rewrite(node: Any) -> Any:
        if isinstance(node, cst.Arg | cst.Return) and isinstance(node.value, cst.Name):
            current = node.value.value
            if current in names and len(names) > 1:
                other = rng.choice([n for n in names if n != current])
                return node.with_changes(value=cst.Name(other))
        return None

    return rewrite


def _noop(node: Any) -> Any:
    """Edits that keep behaviour, so that an edited function is not automatically buggy."""
    mirrored: dict[type, type] = {
        cst.LessThan: cst.GreaterThan,
        cst.GreaterThan: cst.LessThan,
        cst.LessThanEqual: cst.GreaterThanEqual,
        cst.GreaterThanEqual: cst.LessThanEqual,
        cst.Equal: cst.Equal,
        cst.NotEqual: cst.NotEqual,
    }
    simple = m.Name() | m.Integer()
    if isinstance(node, cst.Comparison) and len(node.comparisons) == 1:
        target = node.comparisons[0]
        operator: Any = target.operator
        if (
            type(operator) in mirrored
            and m.matches(node.left, simple)
            and m.matches(target.comparator, simple)
        ):
            new = mirrored[type(operator)](
                whitespace_before=operator.whitespace_before,
                whitespace_after=operator.whitespace_after,
            )
            flipped = target.with_changes(operator=new, comparator=node.left)
            return node.with_changes(left=target.comparator, comparisons=[flipped])
    if (
        isinstance(node, cst.Return)
        and isinstance(node.value, cst.Name | cst.BinaryOperation)
        and not node.value.lpar
    ):
        wrapped = node.value.with_changes(lpar=[cst.LeftParen()], rpar=[cst.RightParen()])
        return node.with_changes(value=wrapped)
    return None


_MUTATORS: dict[BugType, Rewrite] = {
    BugType.OFF_BY_ONE: _off_by_one,
    BugType.WRONG_COMPARISON: _wrong_comparison,
    BugType.WRONG_BOOLEAN_OPERATOR: _wrong_boolean,
    BugType.MISSING_NONE_CHECK: _missing_none_check,
    BugType.SWAPPED_ARGUMENTS: _swapped_arguments,
    BugType.REMOVED_EXCEPTION_HANDLING: _removed_exception_handling,
    BugType.MUTABLE_DEFAULT_ARGUMENT: _mutable_default,
    BugType.WRONG_RETURN_VALUE: _wrong_return,
}
BUG_TYPES = [*_MUTATORS, BugType.WRONG_VARIABLE]


def _parse(code: str) -> cst.Module | None:
    try:
        return cst.parse_module(code)
    except (cst.ParserSyntaxError, cst.CSTValidationError, RecursionError):
        return None


def _checked(result: str | None, code: str) -> str | None:
    return result if result is not None and result != code and parses(result) else None


def _safely(module: cst.Module, rewrite: Rewrite, rng: random.Random) -> str | None:
    try:
        return _apply_random(module, rewrite, rng)
    except (cst.CSTValidationError, RecursionError):  # e.g. `if not(x)` without the `not`
        return None


def mutate(code: str, bug_type: BugType, rng: random.Random) -> str | None:
    module = _parse(code)
    if module is None:
        return None
    if bug_type is BugType.WRONG_VARIABLE:
        rewrite = _wrong_variable(_local_names(module), rng)
    else:
        rewrite = _MUTATORS[bug_type]
    return _checked(_safely(module, rewrite, rng), code)


def rewrite_without_bug(code: str, rng: random.Random) -> str | None:
    module = _parse(code)
    return None if module is None else _checked(_safely(module, _noop, rng), code)
