from collections.abc import Callable

from prguard.retrieval.context import build_context, index_commit
from prguard.retrieval.index import Index

FILES = {
    "src/pkg/__init__.py": "",
    "src/pkg/util.py": "def clamp(x):\n    return max(0, x)\n\n\ndef unused():\n    pass\n",
    "src/pkg/shop.py": (
        "import math\n"
        "import os\n"
        "from pkg.util import clamp\n"
        "from . import util\n\n\n"
        "class Cart:\n"
        "    def total(self, items):\n"
        "        value = math.fsum(items) + self.fee() + mystery()\n"
        "        return util.clamp(value)\n\n"
        "    def fee(self):\n"
        "        return clamp(1)\n"
    ),
    "src/pkg/checkout.py": (
        "from pkg.shop import Cart\n\n\ndef pay(items):\n    return Cart.total(None, items)\n"
    ),
    "tests/test_shop.py": (
        "from pkg.shop import Cart\n\n\ndef test_total():\n    assert Cart.total(Cart(), [])\n"
    ),
}


def test_context_is_ranked_and_complete() -> None:
    context = build_context(Index(FILES), "src/pkg/shop.py", "Cart.total", budget=1000)
    assert context.items == (
        "callee src/pkg/shop.py:Cart.fee",
        "callee src/pkg/util.py:clamp",
        "caller src/pkg/checkout.py:pay",
        "class src/pkg/shop.py:Cart",
        "imports src/pkg/shop.py",
        "test tests/test_shop.py:test_total",
    )
    assert "import math" in context.text and "import os" not in context.text
    assert set(context.unresolved) == {"mystery", "math.fsum"}


def test_items_go_in_whole_or_not_at_all() -> None:
    index = Index(FILES)
    full = build_context(index, "src/pkg/shop.py", "Cart.total", budget=1000)
    small = build_context(index, "src/pkg/shop.py", "Cart.total", budget=30)
    assert small.items and small.skipped
    assert all(block in full.text for block in small.text.split("\n\n"))


def test_unknown_function_gives_no_context() -> None:
    assert build_context(Index(FILES), "src/pkg/shop.py", "nope", budget=100).text == ""


def test_index_reads_a_commit(make_repo: Callable) -> None:
    repo = make_repo()
    sha = repo.commit(FILES)
    index = index_commit(repo.path, sha)
    assert set(index.modules) == set(FILES)
