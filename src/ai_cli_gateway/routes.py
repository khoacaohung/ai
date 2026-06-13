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

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, StreamingResponse

from . import cli_runner, models, security, session_store

router = APIRouter()


def repo_root() -> str:
    return os.environ.get("OSHIMA_REPO_ROOT") or os.environ.get("REPO_ROOT") or os.getcwd()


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

    async def stream():
        session_uuid = session["session_uuid"]
        started = bool(session["started"])
        parts = []
        try:
            async for kind, value in cli_runner.run_claude_stream(
                message, session_uuid, started, session_uuid, root,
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

    return StreamingResponse(stream(), media_type="text/event-stream")
