"""A small fixed set, written for this project, that CI scores on every change.

Each entry is (buggy, fixed). It is far too small to measure quality: it only catches a change
that makes the detector clearly worse.
"""

PAIRS = [
    ("def total(v):\n    return sum(v[1:])", "def total(v):\n    return sum(v)"),
    ("def is_adult(age):\n    return age > 18", "def is_adult(age):\n    return age >= 18"),
    ("def last(v):\n    return v[len(v)]", "def last(v):\n    return v[len(v) - 1]"),
    (
        "def name(u):\n    return u.name.upper()",
        "def name(u):\n    if u is None:\n        return ''\n    return u.name.upper()",
    ),
    (
        "def add(x, acc=[]):\n    acc.append(x)\n    return acc",
        "def add(x, acc=None):\n    acc = [] if acc is None else acc\n    acc.append(x)\n"
        "    return acc",
    ),
    ("def both(a, b):\n    return a or b", "def both(a, b):\n    return a and b"),
    (
        "def read(p):\n    return open(p).read()",
        "def read(p):\n    with open(p) as f:\n        return f.read()",
    ),
    ("def ratio(a, b):\n    return b / a", "def ratio(a, b):\n    return a / b"),
    (
        "def count(v):\n    n = 0\n    for x in v:\n        n = 1\n    return n",
        "def count(v):\n    n = 0\n    for x in v:\n        n += 1\n    return n",
    ),
    (
        "def clamp(x, lo, hi):\n    return max(hi, min(x, lo))",
        "def clamp(x, lo, hi):\n    return max(lo, min(x, hi))",
    ),
]
