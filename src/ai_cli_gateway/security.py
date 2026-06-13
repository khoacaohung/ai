"""
@explanation: EXPLANATION.md
@module: ai_cli_gateway

Authn + input safety. Phase 2: the static bearer-token map is removed; the
bearer is now a session token minted by /auth/login and validated O(1) via
auth_store. Pure stdlib otherwise. The endpoint is a remote-exec surface, so
every helper fails closed.
"""
from __future__ import annotations

import base64
import binascii
import os
import re
import time
from typing import Dict, List, Optional, Tuple

from . import auth_store

ID_RE = re.compile(r"^[A-Za-z0-9._@-]{1,128}$")
MAX_MESSAGE_BYTES = 32 * 1024

# Image attachments (Phase 3 vision): the client sends base64 data URLs; the
# gateway decodes them to temp files that `claude` reads via the Read tool.
# Caps fail closed — this endpoint is a remote-exec surface.
MAX_IMAGES = 4
MAX_IMAGE_BYTES = 5 * 1024 * 1024  # per image, decoded
# Allowed image mime subtypes -> on-disk extension claude's Read understands.
_IMAGE_EXT = {"png": "png", "jpeg": "jpg", "jpg": "jpg", "webp": "webp", "gif": "gif"}
DATA_URL_RE = re.compile(r"^data:image/([A-Za-z0-9.+-]+);base64,(.+)$", re.DOTALL)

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


def cap_message(message: Optional[str], allow_empty: bool = False) -> str:
    """Validate the user message. With allow_empty=True an empty/missing message
    is accepted (used for image-only turns); the size cap always applies."""
    if not isinstance(message, str) or message == "":
        if allow_empty and (message is None or message == ""):
            return ""
        raise GatewayError("message is required", status=400)
    if len(message.encode("utf-8")) > MAX_MESSAGE_BYTES:
        raise GatewayError("message too large", status=413)
    return message


def validate_images(value: object) -> List[Tuple[str, bytes]]:
    """Validate optional image attachments and return decoded (ext, bytes) pairs.

    Accepts a list of `data:image/<type>;base64,<payload>` strings. Missing/None
    yields []. Fails closed: non-list -> 400, too many -> 400, bad mime/base64 ->
    400, oversized decoded image -> 413. Never logs image content.
    """
    if value is None:
        return []
    if not isinstance(value, list):
        raise GatewayError("images must be a list of data URLs", status=400)
    if len(value) > MAX_IMAGES:
        raise GatewayError(f"too many images (max {MAX_IMAGES})", status=400)
    out: List[Tuple[str, bytes]] = []
    for item in value:
        if not isinstance(item, str):
            raise GatewayError("each image must be a data URL string", status=400)
        match = DATA_URL_RE.match(item.strip())
        if not match:
            raise GatewayError("image must be a data:image/*;base64 URL", status=400)
        subtype = match.group(1).lower()
        ext = _IMAGE_EXT.get(subtype)
        if ext is None:
            raise GatewayError("unsupported image type (png/jpeg/webp/gif only)", status=400)
        try:
            raw = base64.b64decode(match.group(2), validate=True)
        except (binascii.Error, ValueError):
            raise GatewayError("invalid base64 image data", status=400)
        if not raw:
            raise GatewayError("empty image", status=400)
        if len(raw) > MAX_IMAGE_BYTES:
            raise GatewayError("image too large", status=413)
        out.append((ext, raw))
    return out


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
