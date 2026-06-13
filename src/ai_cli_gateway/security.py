"""
@explanation: EXPLANATION.md
@module: ai_cli_gateway

Authn + input safety for the gateway. Pure stdlib (no FastAPI) so it can be
unit-tested anywhere. The endpoint is a remote-exec surface, so every helper
here fails closed.
"""
from __future__ import annotations

import hmac
import json
import os
import re
import time
from pathlib import Path
from typing import Dict, Optional

ID_RE = re.compile(r"^[A-Za-z0-9._@-]{1,128}$")
MAX_MESSAGE_BYTES = 32 * 1024
# Shape of the codex_safe_edit_core fallback owner `f"{USER}-{getppid()}"`.
FALLBACK_OWNER_RE = re.compile(r"^[^-]+-\d+$")

# Env names (kept as named constants per the round-3 residual).
TOKENS_INLINE_ENV = "AI_CLI_GATEWAY_TOKENS"      # JSON object {token: user}
TOKEN_STORE_ENV = "AI_CLI_TOKEN_STORE"           # path to JSON file, MUST be outside repo
RATE_MAX_ENV = "AI_CLI_RATE_MAX"                 # max requests per window (default 30)
RATE_WINDOW_ENV = "AI_CLI_RATE_WINDOW"           # window seconds (default 60)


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


def _load_token_map() -> Dict[str, str]:
    inline = os.environ.get(TOKENS_INLINE_ENV)
    if inline:
        try:
            data = json.loads(inline)
        except json.JSONDecodeError as exc:
            raise GatewayError("token store misconfigured", status=500) from exc
        if isinstance(data, dict):
            return {str(k): str(v) for k, v in data.items()}
    store = os.environ.get(TOKEN_STORE_ENV)
    if store and Path(store).is_file():
        try:
            data = json.loads(Path(store).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise GatewayError("token store misconfigured", status=500) from exc
        if isinstance(data, dict):
            return {str(k): str(v) for k, v in data.items()}
    return {}


def resolve_user_from_token(authorization: Optional[str]) -> str:
    """Map a bearer token to its user via constant-time compare, or raise 401."""
    if not authorization or not authorization.startswith("Bearer "):
        raise GatewayError("missing bearer token", status=401)
    presented = authorization[len("Bearer "):].strip()
    if not presented:
        raise GatewayError("missing bearer token", status=401)
    for token, user in _load_token_map().items():
        if hmac.compare_digest(presented, token):
            return user
    raise GatewayError("invalid token", status=401)


def assert_token_store_outside_repo(repo_root: str) -> None:
    """Startup guard: a file-based token store must not live under the repo,
    because the agent is allowed Read/Grep and could exfiltrate all tokens."""
    store = os.environ.get(TOKEN_STORE_ENV)
    if not store:
        return
    repo_real = Path(os.path.realpath(repo_root))
    store_real = Path(os.path.realpath(store))
    try:
        store_real.relative_to(repo_real)
    except ValueError:
        return  # good: outside repo
    raise RuntimeError(
        f"AI_CLI_TOKEN_STORE must live OUTSIDE the repo ({store_real} is under {repo_real})"
    )


class RateLimiter:
    """Per-user fixed-window counter. In-process only (Phase 1 runs workers=1)."""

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
