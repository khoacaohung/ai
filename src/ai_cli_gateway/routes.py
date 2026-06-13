"""
@explanation: EXPLANATION.md
@module: ai_cli_gateway

HTTP surface: a single SSE chat endpoint. Validation/authn errors map to JSON
status codes (400/401/403/413/429/501); a per-conversation in-flight guard
returns 409. The stream emits `data: ` frames compatible with the existing
NextJS chat client. No prompt/output is ever logged.
"""
from __future__ import annotations

import json
import os
import shutil
import uuid
from typing import List, Optional, Tuple

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, StreamingResponse

from . import auth_store, auth_totp, cli_runner, models, security, session_store, user_directory

router = APIRouter()

# Per-turn image attachments land here (gitignored) so the in-repo `claude` can
# Read them; the directory is deleted after the turn (see chat() finally).
UPLOAD_DIR_NAME = ".ai-cli-uploads"


def repo_root() -> str:
    return os.environ.get("OSHIMA_REPO_ROOT") or os.environ.get("REPO_ROOT") or os.getcwd()


def _persist_images(
    root: str, images: List[Tuple[str, bytes]]
) -> Tuple[Optional[str], List[str]]:
    """Write validated images to a fresh unguessable per-turn dir under the repo
    so `claude`'s Read tool (which only reads inside the working tree) can view
    them. Returns (turn_dir, absolute_paths); ([] when no images)."""
    if not images:
        return None, []
    turn_dir = os.path.join(root, UPLOAD_DIR_NAME, uuid.uuid4().hex)
    os.makedirs(turn_dir, exist_ok=True)
    paths: List[str] = []
    for index, (ext, raw) in enumerate(images):
        path = os.path.join(turn_dir, f"{index}.{ext}")
        with open(path, "wb") as handle:
            handle.write(raw)
        paths.append(os.path.realpath(path))
    return turn_dir, paths


def _store_path() -> str:
    return os.environ.get("AI_CLI_SESSION_STORE") or os.path.join(
        repo_root(), ".ai-cli-sessions", "sessions.json"
    )


_STORE = session_store.SessionStore(_store_path())
_RATE = security.RateLimiter()


def _sse(obj: dict) -> str:
    return "data: " + json.dumps(obj, ensure_ascii=False) + "\n\n"


@router.post("/api/v2/ai-cli/chat")
async def chat(request: Request):
    try:
        token_user = security.resolve_user_from_token(request.headers.get("authorization"))
        try:
            payload = await request.json()
        except Exception as exc:  # malformed body
            raise security.GatewayError("invalid JSON body", status=400) from exc
        req = models.ChatRequest.from_payload(payload, token_user)
        _RATE.check(req.user)
    except security.GatewayError as exc:
        return JSONResponse(status_code=exc.status, content={"error": exc.message})

    session = _STORE.get_or_create(req.user, req.conversation_id, req.cli)
    if not _STORE.try_acquire_inflight(req.user, req.conversation_id):
        return JSONResponse(
            status_code=409,
            content={"error": "a turn is already running for this conversation"},
        )

    root = repo_root()
    user = req.user
    conversation_id = req.conversation_id
    message = req.message
    img_dir, image_paths = _persist_images(root, req.images)

    async def stream():
        session_uuid = session["session_uuid"]
        started = bool(session["started"])
        parts = []
        try:
            async for kind, value in cli_runner.run_claude_stream(
                message, session_uuid, started, session_uuid, root, image_paths=image_paths,
            ):
                if kind == "session":
                    session_uuid = value
                elif kind == "token":
                    parts.append(value)
                    yield _sse({"token": value})
            _STORE.mark_started(user, conversation_id, session_uuid)
            yield _sse({"done": True, "full_response": "".join(parts), "session_id": session_uuid})
        except Exception as exc:  # never leak prompt/output content in errors
            yield _sse({
                "done": True,
                "error": "gateway_error:" + type(exc).__name__,
                "full_response": "".join(parts),
                "session_id": session_uuid,
            })
        finally:
            _STORE.release_inflight(user, conversation_id)
            if img_dir:
                shutil.rmtree(img_dir, ignore_errors=True)

    return StreamingResponse(stream(), media_type="text/event-stream")


@router.post("/api/v2/ai-cli/auth/login")
async def auth_login(request: Request):
    """TOTP login: {user, code} -> session token. Identical failure shape for
    unknown-user / wrong-code / replay; 429 when locked; no early return."""
    ip = request.client.host if request.client else "unknown"
    try:
        payload = await request.json()
    except Exception:
        payload = {}
    if not isinstance(payload, dict):
        payload = {}
    raw_user = payload.get("user")
    user = raw_user if (isinstance(raw_user, str) and security.ID_RE.match(raw_user)) else ""
    raw_code = payload.get("code")
    code = raw_code if isinstance(raw_code, str) else ""

    if auth_store.is_locked(ip, user):
        return JSONResponse(status_code=429, content={"error": "too many attempts, try again later"})

    now = auth_store.now_epoch()
    # Two gates: (1) email must be an enabled auth-role user (ocrm_auth_user) AND
    # (2) the code must match the ONE shared TOTP secret. No early return for
    # unknown/unauthorized so timing does not reveal which emails exist.
    authorized = await user_directory.email_is_authorized(user) if user else False
    secret = auth_store.get_shared_secret()
    probe_secret = secret if secret is not None else auth_totp.random_base32()
    matched = auth_totp.verify(probe_secret, code, now)
    ok = authorized and secret is not None and matched is not None and auth_store.accept_step(user, matched)
    if not ok:
        auth_store.record_login_attempt(ip, user)
        return JSONResponse(status_code=401, content={"error": "invalid login"})

    token, ttl = auth_store.create_session(user)
    return JSONResponse(status_code=200, content={"token": token, "expires_in": ttl, "user": user})
