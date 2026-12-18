import ast
import textwrap

from agent.clients.sentry_client import ExceptionInfo, Frame, SentryEvent
from agent.repos.code_context import build_code_context, find_symbol

SRC = textwrap.dedent('''\
    """Doc."""
    import os

    LIMIT = 3


    def helper(x):
        return x + 1


    class Cart:
        TAX = 0.1

        @staticmethod
        def total(items):
            return sum(items) / len(items)
''')


def test_find_symbol_by_line_and_method_qualname():
    tree = ast.parse(SRC)
    assert find_symbol(tree, 16, "total")[0] == "Cart.total"
    assert find_symbol(tree, 8, "helper")[0] == "helper"


def test_find_symbol_falls_back_to_name_when_lines_moved():
    tree = ast.parse(SRC)
    assert find_symbol(tree, 8, "total")[0] == "Cart.total"   # stale line number
    assert find_symbol(tree, 999, "helper")[0] == "helper"
    assert find_symbol(tree, 999, "missing") is None


def _event(frames):
    return SentryEvent(id="e", issue_id="1", title="t", timestamp="", tags={},
                       exceptions=[ExceptionInfo("ZeroDivisionError", "division by zero", frames)])


def test_build_code_context(tmp_path):
    (tmp_path / "shop").mkdir()
    (tmp_path / "shop" / "cart.py").write_text(SRC)
    (tmp_path / "shop" / "api.py").write_text("from shop.cart import Cart\n\n\ndef handle(items):\n    return Cart.total(items)\n")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_cart.py").write_text("def test_x():\n    assert True\n")

    chunks = build_code_context(tmp_path, _event([
        Frame("lib/runner.py", "run", 3, in_app=False),
        Frame("shop/api.py", "handle", 5, in_app=True),
        Frame("shop/cart.py", "total", 16, in_app=True),
        Frame("/usr/lib/python3.11/statistics.py", "mean", 1, in_app=False),
    ]))
    kinds = [(c.kind, c.path, c.symbol) for c in chunks]
    assert kinds[0] == ("function", "shop/cart.py", "Cart.total")      # raising frame first
    assert chunks[0].start_line == 14                                   # includes decorator
    assert ("module_header", "shop/cart.py", "<module>") in kinds
    assert ("test_file", "tests/test_cart.py", "<tests>") in kinds
    assert ("function", "shop/api.py", "handle") in kinds
    header = next(c for c in chunks if c.kind == "module_header" and c.path == "shop/cart.py")
    assert "LIMIT = 3" in header.code and "import os" in header.code
    assert not any(c.path.startswith("lib/") for c in chunks)          # system frames skipped
