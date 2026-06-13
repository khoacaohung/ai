"""
@explanation: ../EXPLANATION.md
@module: ai_cli_gateway

Unit tests for the read-only data MCP: static read-only tool surface, happy-path
delegation, and the ADVERSARIAL fail-closed credential firewall (a mocked
executor that deliberately returns a fake DSN must NOT leak it to the agent).
"""
import os
import sys
import unittest
from dataclasses import dataclass

SRC = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, SRC)

from ai_cli_gateway import data_read_mcp as mcp  # noqa: E402


@dataclass
class FakeResult:
    text: str


class TestToolSurface(unittest.TestCase):
    def test_only_readonly_tools_registered(self):
        # The exposed tool surface must equal the static read-only allow-list —
        # no extra/write tools, no dynamic registry walk.
        self.assertEqual(
            tuple(t["name"] for t in mcp.TOOLS),
            mcp.READONLY_TOOL_NAMES,
        )
        self.assertEqual(mcp.READONLY_TOOL_NAMES, ("price_stock_lookup",))


class TestPriceStockLookup(unittest.TestCase):
    def tearDown(self):
        # Restore the real executor shim between tests.
        import importlib
        importlib.reload(mcp)

    def test_price_stock_tool_returns_rendered_text(self):
        mcp._call_price_stock = lambda query, sender: FakeResult("Top 10 SP giá lẻ cao nhất: ...")
        out = mcp.price_stock_lookup("top 10 sp giá lẻ cao nhất")
        self.assertTrue(out["ok"])
        self.assertIn("Top 10", out["answer"])

    def test_none_result_is_not_an_error(self):
        mcp._call_price_stock = lambda query, sender: None
        out = mcp.price_stock_lookup("hôm nay trời đẹp")
        self.assertTrue(out["ok"])

    def test_output_fails_closed_on_credential(self):
        # Adversarial: executor returns a fake DSN with an embedded password.
        leak = "Kết quả: postgresql://postgres:s3cr3t@localhost:5432/bravo_sync"
        mcp._call_price_stock = lambda query, sender: FakeResult(leak)
        with self.assertRaises(mcp.DataReadError):
            mcp.price_stock_lookup("top 10 sp")
        # The firewall must trip on the DSN pattern.
        self.assertTrue(mcp.output_has_credential(leak))

    def test_fails_closed_on_pgpassword(self):
        leak = "PGPASSWORD='abc' psql -h localhost -U postgres"
        mcp._call_price_stock = lambda query, sender: FakeResult(leak)
        with self.assertRaises(mcp.DataReadError):
            mcp.price_stock_lookup("giá sp X")

    def test_clean_output_passes_firewall(self):
        self.assertFalse(mcp.output_has_credential("Giá lẻ: 1.200.000đ, tồn: 5"))


class TestDispatch(unittest.TestCase):
    def tearDown(self):
        import importlib
        importlib.reload(mcp)

    def test_handle_tool_call_dispatches(self):
        mcp._call_price_stock = lambda query, sender: FakeResult("ok-data")
        result = mcp.handle_tool_call("price_stock_lookup", {"query": "giá"})
        self.assertIn("structuredContent", result)
        self.assertTrue(result["structuredContent"]["ok"])

    def test_unknown_tool_raises(self):
        with self.assertRaises(mcp.DataReadError):
            mcp.handle_tool_call("delete_everything", {})


if __name__ == "__main__":
    unittest.main()
