"""
@explanation: EXPLANATION.md
@module: ai_cli_gateway

Request model + validation. Plain dataclass (no pydantic) so the validation
path is unit-testable without web dependencies.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict

from .security import GatewayError, cap_message, sanitize_id

SUPPORTED_CLIS = ("claude",)          # Phase 1: Claude only
KNOWN_CLIS = ("claude", "codex")      # codex is known but not yet supported -> 501


@dataclass
class ChatRequest:
    user: str
    conversation_id: str
    message: str
    cli: str = "claude"

    @staticmethod
    def from_payload(payload: Dict[str, Any], token_user: str) -> "ChatRequest":
        if not isinstance(payload, dict):
            raise GatewayError("invalid JSON body", status=400)

        cli = payload.get("cli", "claude")
        if not isinstance(cli, str) or cli not in KNOWN_CLIS:
            raise GatewayError("unknown cli (use claude or codex)", status=400)
        if cli not in SUPPORTED_CLIS:
            raise GatewayError(f"cli '{cli}' not supported yet", status=501)

        user = sanitize_id(payload.get("user"), "user")
        # The token identifies the caller; the body must not impersonate someone else.
        if user != token_user:
            raise GatewayError("user does not match token", status=403)

        conversation_id = sanitize_id(payload.get("conversation_id"), "conversation_id")
        message = cap_message(payload.get("message"))
        return ChatRequest(user=user, conversation_id=conversation_id, message=message, cli=cli)
