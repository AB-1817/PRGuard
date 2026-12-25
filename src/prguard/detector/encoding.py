"""Turn a function into token ids of bounded length."""

from collections.abc import Callable, Sequence

Tokenize = Callable[[str], list[int]]


def encode(
    code: str,
    tokenize: Tokenize,
    prefix: Sequence[int],
    suffix: Sequence[int],
    max_length: int,
    focus_lines: Sequence[int] = (),
) -> tuple[list[int], bool]:
    """Return ids and whether anything was cut.

    Without `focus_lines` the head is kept. With them, the window is centred on those
    1-based lines. Focus lines must be the lines a PR would show as changed, for buggy and
    clean functions alike, otherwise the window position would reveal the label.
    """
    body_limit = max_length - len(prefix) - len(suffix)
    pieces = [tokenize(line) for line in code.splitlines(keepends=True)]
    body = [token for piece in pieces for token in piece]
    if len(body) <= body_limit:
        return [*prefix, *body, *suffix], False
    start = 0
    if focus_lines:
        first = sum(len(p) for p in pieces[: min(focus_lines) - 1])
        last = sum(len(p) for p in pieces[: max(focus_lines)])
        centre = (first + min(last, first + body_limit)) // 2
        start = max(0, min(centre - body_limit // 2, len(body) - body_limit))
    return [*prefix, *body[start : start + body_limit], *suffix], True
