#!/usr/bin/env python3
"""
@explanation: EXPLANATION.md
@module: ai_cli_gateway

MCP stdio server: read-only Oshima data lookups (prices/stock) for the gateway
agent. Thin bridge over the existing read-only executors in the "AI Agent"
project (reached via OSHIMA_AI_AGENT_DIR); credentials + query logic live in
those executors/FastAPI, never here. Two safety properties:

  1. TOOLS is a HARD-CODED static read-only allow-list — never a dynamic walk of
     the executor registry — so a write/mutating handler can never become
     reachable from the agent.
  2. A fail-closed credential firewall runs on every tool output: if it matches
     a credential/DSN pattern the tool returns an error instead of leaking it.

The stdin/stdout JSON-RPC framing mirrors scripts/codex_safe_edit_mcp.py.
"""
from __future__ import annotations

import json
import os
import re
import sys
from typing import Any

PROTOCOL_VERSION = "2024-11-05"
SERVER_NAME = "oshima-data-read"
SERVER_VERSION = "0.1.0"

AI_AGENT_DIR_ENV = "OSHIMA_AI_AGENT_DIR"
SENDER_EMAIL_ENV = "OSHIMA_DATA_SENDER_EMAIL"

# Static, hard-coded read-only tool surface. NEVER expand this by importing the
# executor registry — only handlers proven read-only may be listed by name.
READONLY_TOOL_NAMES = ("price_stock_lookup",)

# Fail-closed credential firewall. If a tool's rendered output matches any of
# these, the call returns an error rather than forwarding a secret to the agent.
# Covers DSN-embedded passwords and common credential markers.
CREDENTIAL_PATTERNS = (
    re.compile(r"postgres(?:ql)?://[^ \t\r\n]*:[^@ \t\r\n]+@", re.IGNORECASE),
    re.compile(r"PGPASSWORD", re.IGNORECASE),
    re.compile(r"dbname=[^ \t\r\n]*password=", re.IGNORECASE),
    re.compile(r"password\s*[=:]\s*['\"][^'\"]+['\"]", re.IGNORECASE),
)


class DataReadError(Exception):
    def __init__(self, message: str, code: int = -32001) -> None:
        super().__init__(message)
        self.code = code


def output_has_credential(text: str) -> bool:
    """True if the rendered output matches any credential/DSN pattern."""
    return any(pattern.search(text or "") for pattern in CREDENTIAL_PATTERNS)


def _call_price_stock(query: str, sender_email: str) -> Any:
    """Lazy-import the server-side read-only executor and run the lookup.
    Isolated + tiny so unit tests monkeypatch this without the AI Agent deps."""
    agent_dir = os.environ.get(AI_AGENT_DIR_ENV, "").strip()
    if agent_dir and agent_dir not in sys.path:
        sys.path.insert(0, agent_dir)
    from mattermost_price_stock_tools import run_price_stock_lookup  # type: ignore

    return run_price_stock_lookup(query, sender_email, decision=None)


def price_stock_lookup(query: str) -> dict[str, Any]:
    """Read-only price/stock answer. Fails closed if the executor output carries
    anything that looks like a credential."""
    sender_email = os.environ.get(SENDER_EMAIL_ENV, "").strip()
    result = _call_price_stock(query, sender_email)
    text = getattr(result, "text", None) if result is not None else None
    if not text:
        return {"ok": True, "answer": "Không phải câu hỏi giá/tồn, hoặc chưa resolve được sản phẩm."}
    if output_has_credential(text):
        # Never forward a credential-bearing payload to the agent.
        raise DataReadError("output blocked: matched a credential pattern (fail-closed)")
    return {"ok": True, "answer": text}


def tool_result(payload: dict[str, Any], is_error: bool = False) -> dict[str, Any]:
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    result: dict[str, Any] = {
        "content": [{"type": "text", "text": text}],
        "structuredContent": payload,
    }
    if is_error:
        result["isError"] = True
    return result


TOOLS = [
    {
        "name": "price_stock_lookup",
        "description": (
            "Read-only Oshima price/stock lookup. Input a Vietnamese price or stock "
            "question (giá, tồn kho, còn hàng, bảng giá, top sản phẩm theo giá). "
            "Returns a rendered answer from the pricing/warehouse capability. "
            "No writes, no SQL, no credentials."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {"query": {"type": "string"}},
            "required": ["query"],
            "additionalProperties": False,
        },
    },
]

# Defensive invariant: the exposed tool surface must equal the static read-only
# allow-list. A test also asserts this, but fail fast at import too.
assert tuple(tool["name"] for tool in TOOLS) == READONLY_TOOL_NAMES


def handle_tool_call(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    if name == "price_stock_lookup":
        query = str(arguments.get("query", ""))
        return tool_result(price_stock_lookup(query))
    raise DataReadError(f"Unknown tool: {name}", code=-32601)


def send_message(message: dict[str, Any]) -> None:
    encoded = json.dumps(message, ensure_ascii=False).encode("utf-8")
    sys.stdout.buffer.write(f"Content-Length: {len(encoded)}\r\n\r\n".encode("ascii"))
    sys.stdout.buffer.write(encoded)
    sys.stdout.buffer.flush()


def read_message() -> dict[str, Any] | None:
    headers: dict[str, str] = {}
    while True:
        line = sys.stdin.buffer.readline()
        if not line:
            return None
        if line in (b"\r\n", b"\n"):
            break
        if b":" not in line:
            continue
        key, value = line.decode("utf-8").split(":", 1)
        headers[key.strip().lower()] = value.strip()

    content_length = int(headers.get("content-length", "0"))
    if content_length <= 0:
        return None
    payload = sys.stdin.buffer.read(content_length)
    if not payload:
        return None
    return json.loads(payload.decode("utf-8"))


def send_error(request_id: Any, code: int, message: str) -> None:
    send_message({"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}})


def main() -> int:
    while True:
        message = read_message()
        if message is None:
            return 0

        method = message.get("method")
        request_id = message.get("id")
        params = message.get("params", {})
        if request_id is None:
            continue

        try:
            if method == "initialize":
                send_message({
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "result": {
                        "protocolVersion": PROTOCOL_VERSION,
                        "capabilities": {"tools": {}},
                        "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
                    },
                })
                continue
            if method == "ping":
                send_message({"jsonrpc": "2.0", "id": request_id, "result": {}})
                continue
            if method == "tools/list":
                send_message({"jsonrpc": "2.0", "id": request_id, "result": {"tools": TOOLS}})
                continue
            if method == "tools/call":
                name = params.get("name")
                arguments = params.get("arguments", {})
                try:
                    result = handle_tool_call(str(name), arguments)
                except DataReadError as exc:
                    result = tool_result({"ok": False, "error": str(exc), "code": exc.code}, is_error=True)
                send_message({"jsonrpc": "2.0", "id": request_id, "result": result})
                continue
            send_error(request_id, -32601, f"Method not found: {method}")
        except DataReadError as exc:
            send_error(request_id, exc.code, str(exc))
        except Exception as exc:  # pragma: no cover - last-resort protocol guard
            send_error(request_id, -32001, f"Internal server error: {exc}")


if __name__ == "__main__":
    raise SystemExit(main())
