"""
@explanation: EXPLANATION.md
@module: ai_cli_gateway

Authn + input safety. Phase 2: the static bearer-token map is removed; the
bearer is now a session token minted by /auth/login and validated O(1) via
auth_store. Pure stdlib otherwise. The endpoint is a remote-exec surface, so
every helper fails closed.
"""
from __future__ import annotations

import os
import re
import time
from typing import Dict, Optional

from . import auth_store

ID_RE = re.compile(r"^[A-Za-z0-9._@-]{1,128}$")
MAX_MESSAGE_BYTES = 32 * 1024

RATE_MAX_ENV = "AI_CLI_RATE_MAX"       # chat requests per window (default 30)
RATE_WINDOW_ENV = "AI_CLI_RATE_WINDOW" # window seconds (default 60)


class GatewayError(Exception):
    """Carries an HTTP status so routes can translate it to a JSON response."""

    def __init__(self, message: str, status: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status = status


def sanitize_id(value: Optional[str], field: str) -> str:
    """Return a validated id or raise GatewayError(400). Never returns empty."""
    if not isinstance(value, str) or not ID_RE.match(value):
        raise GatewayError(f"invalid or missing field: {field}", status=400)
    return value


def cap_message(message: Optional[str]) -> str:
    if not isinstance(message, str) or message == "":
        raise GatewayError("message is required", status=400)
    if len(message.encode("utf-8")) > MAX_MESSAGE_BYTES:
        raise GatewayError("message too large", status=413)
    return message


def resolve_user_from_token(authorization: Optional[str]) -> str:
    """Validate the bearer as a minted session token (O(1) lookup) -> user.

    Missing header and invalid/expired/unknown token both fail with 401; the
    token is never logged. Session-miss and expiry collapse to the same shape so
    nothing leaks which tokens once existed.
    """
    if not authorization or not authorization.startswith("Bearer "):
        raise GatewayError("missing bearer token", status=401)
    token = authorization[len("Bearer "):].strip()
    user = auth_store.validate_session(token)
    if not user:
        raise GatewayError("invalid token", status=401)
    return user


class RateLimiter:
    """Per-user fixed-window counter for chat. In-process (gateway runs workers=1)."""

    def __init__(self, max_requests: Optional[int] = None, window_seconds: Optional[int] = None) -> None:
        self.max_requests = max_requests if max_requests is not None else int(os.environ.get(RATE_MAX_ENV, "30"))
        self.window = window_seconds if window_seconds is not None else int(os.environ.get(RATE_WINDOW_ENV, "60"))
        self._hits: Dict[str, list] = {}

    def check(self, user: str, now: Optional[float] = None) -> None:
        current = now if now is not None else time.time()
        window_start = current - self.window
        hits = [t for t in self._hits.get(user, []) if t >= window_start]
        if len(hits) >= self.max_requests:
            raise GatewayError("rate limit exceeded", status=429)
        hits.append(current)
        self._hits[user] = hits


def redact(text: str) -> str:
    """Collapse free text to a length marker so message/token content never logs."""
    if not isinstance(text, str):
        return "<non-text>"
    return f"<redacted {len(text)} chars>"
