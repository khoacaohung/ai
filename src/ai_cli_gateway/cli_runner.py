"""
@explanation: EXPLANATION.md
@module: ai_cli_gateway

Builds the headless `claude -p` invocation and streams its stream-json output
as text tokens. Enforcement model: built-in mutators + Bash are DENIED and only
Read/Grep/Glob + the MCP safe-edit tools are ALLOWED, so every write flows
through codex_safe_edit_core (which gates TASK_READY/lock/timezone/line-limit).
Identity is keyed per user by setting both CODEX_THREAD_ID and CLAUDE_SESSION_ID
to the same value. Prompt is fed via stdin; spawn uses an arg list (no shell).
"""
from __future__ import annotations

import asyncio
import json
import os
import re
from typing import AsyncIterator, List, Optional, Tuple

CLAUDE_BIN_ENV = "AI_CLI_CLAUDE_BIN"
MODEL_ENV = "AI_CLI_CLAUDE_MODEL"
# VS Code interactive sessions run on Opus; pin the headless run to match so the
# app path follows CLAUDE.md/module_tasks as well as the IDE does. Override per env.
DEFAULT_MODEL = "opus"
# Oshima enforcement hooks (enforce-module-read, check_workflow, ...) do NOT fire
# under `claude -p` headless (verified spike, see EXPLANATION.md), so the central
# control never steers the app turn. We compensate with --append-system-prompt
# carrying the same reading order the PreToolUse block would enforce. Disable with
# AI_CLI_OSHIMA_INJECT=0.
OSHIMA_INJECT_ENV = "AI_CLI_OSHIMA_INJECT"
# Read-only data tools (price/stock) exposed via the oshima-data-read MCP. Gated
# by AI_CLI_DATA_TOOLS (default on): when off, the names are omitted from the
# allow-list so the agent cannot call them even if the MCP server is loaded
# (--strict-mcp-config only controls which servers load, not tool permission).
DATA_TOOLS_ENV = "AI_CLI_DATA_TOOLS"
DATA_TOOL_NAMES: List[str] = ["mcp__oshima-data-read__price_stock_lookup"]
OSHIMA_STEERING = (
    "Bạn đang làm việc trong repo tuân thủ Oshima Workflow. Đây là chế độ headless "
    "(claude -p): các hook enforcement KHÔNG tự chạy, nên chỉ dẫn dưới đây là nguồn "
    "tuân thủ chính.\n"
    "TRƯỚC khi trả lời hoặc đọc/sửa code trong src/ hay app/, BẮT BUỘC đọc theo thứ tự: "
    "(1) CLAUDE.md → (2) module_tasks/<module liên quan>.md (theo dòng `> Wiki:` và "
    "`> Skill:`) → (3) wiki/skill liên kết → (4) EXPLANATION.md của module → (5) mới đọc "
    "source files.\n"
    "Khi user hỏi về một vấn đề/tính năng, hãy xác định module liên quan trong "
    "module_tasks/ và đọc file đó TRƯỚC khi kết luận. Không trả lời chung chung khi chưa "
    "đọc module."
)
# Shape of codex_safe_edit_core's fallback owner `f"{USER}-{getppid()}"`.
FALLBACK_OWNER_RE = re.compile(r"^[^-]+-\d+$")

ALLOWED_TOOLS: List[str] = [
    "Read", "Grep", "Glob",
    "mcp__bravo-safe-edit__safe_write_file",
    "mcp__bravo-safe-edit__safe_replace_text",
    "mcp__bravo-safe-edit__acquire_file_lock",
    "mcp__bravo-safe-edit__release_file_lock",
    "mcp__bravo-safe-edit__get_file_lock_status",
]
DISALLOWED_TOOLS: List[str] = [
    "Bash", "Edit", "Write", "MultiEdit", "NotebookEdit", "WebFetch", "WebSearch",
]
# Flag spellings are pinned here so the Phase-0-verified set drops in one place.
BASE_FLAGS: List[str] = [
    "-p", "--output-format", "stream-json", "--verbose", "--include-partial-messages",
    "--mcp-config", ".mcp.json", "--strict-mcp-config", "--permission-mode", "default",
]
WORKSPACE_ENV_VARS = (
    "AI_GOV_WORKSPACE_ROOT", "BRAVO_WORKSPACE_ROOT", "OSHIMA_REPO_ROOT",
    "REPO_ROOT", "CLAUDE_PROJECT_DIR",
)
FORBIDDEN_FLAGS = ("acceptEdits", "bypassPermissions")


def claude_command() -> List[str]:
    """Resolve the claude executable. A JSON-array env value lets tests point at
    a stub (e.g. ["<python>", "<stub.py>"]); otherwise it is a single binary."""
    raw = os.environ.get(CLAUDE_BIN_ENV, "claude").strip()
    if raw.startswith("["):
        return [str(x) for x in json.loads(raw)]
    return [raw]


def claude_model() -> str:
    """Headless model, pinned to match the IDE (Opus). Override via AI_CLI_CLAUDE_MODEL."""
    return os.environ.get(MODEL_ENV, DEFAULT_MODEL).strip() or DEFAULT_MODEL


def oshima_inject_enabled() -> bool:
    """Whether to append the Oshima reading-order steering. On unless explicitly off."""
    return os.environ.get(OSHIMA_INJECT_ENV, "1").strip().lower() not in ("0", "false", "no", "off", "")


def data_tools_enabled() -> bool:
    """Whether to allow the read-only data MCP tools. On unless explicitly off."""
    return os.environ.get(DATA_TOOLS_ENV, "1").strip().lower() not in ("0", "false", "no", "off", "")


def build_claude_argv(session_uuid: str, started: bool, command: Optional[List[str]] = None) -> List[str]:
    cmd = list(command) if command is not None else claude_command()
    argv = cmd + list(BASE_FLAGS)
    argv += ["--model", claude_model()]
    if oshima_inject_enabled():
        argv += ["--append-system-prompt", OSHIMA_STEERING]
    allowed = list(ALLOWED_TOOLS)
    if data_tools_enabled():
        allowed += DATA_TOOL_NAMES
    argv += ["--allowedTools"] + allowed
    argv += ["--disallowedTools"] + DISALLOWED_TOOLS
    argv += (["--resume", session_uuid] if started else ["--session-id", session_uuid])
    if any(flag in argv for flag in FORBIDDEN_FLAGS):
        raise ValueError("argv must never grant a bypassing permission mode")
    return argv


def build_env(base_env: dict, owner_id: str, repo_root: str) -> dict:
    """Set BOTH identity vars to the same per-user value and pin every workspace
    root to the realpath repo, so the MCP and hook lock owners/dirs converge."""
    if not owner_id or FALLBACK_OWNER_RE.match(owner_id):
        raise ValueError("owner_id must be non-empty and not the USER-ppid fallback shape")
    repo_real = os.path.realpath(repo_root)
    env = dict(base_env)
    env["CODEX_THREAD_ID"] = owner_id
    env["CLAUDE_SESSION_ID"] = owner_id
    for var in WORKSPACE_ENV_VARS:
        env[var] = repo_real
    return env


def parse_stream_json_line(line: str) -> Optional[str]:
    """Map one stream-json line to an output text chunk, or None. Tolerant of
    partial-message deltas and full assistant messages. Never logs the raw line."""
    stripped = line.strip()
    if not stripped:
        return None
    try:
        obj = json.loads(stripped)
    except json.JSONDecodeError:
        return None
    if not isinstance(obj, dict):
        return None
    kind = obj.get("type")
    if kind == "stream_event":
        event = obj.get("event") or {}
        if event.get("type") == "content_block_delta":
            delta = event.get("delta") or {}
            if delta.get("type") == "text_delta" and isinstance(delta.get("text"), str):
                return delta["text"]
        return None
    if kind == "assistant":
        message = obj.get("message") or {}
        parts = message.get("content") or []
        texts = [p.get("text", "") for p in parts if isinstance(p, dict) and p.get("type") == "text"]
        joined = "".join(texts)
        return joined or None
    return None


def build_prompt(message: str, image_paths: Optional[List[str]] = None) -> str:
    """Compose the stdin prompt. With image paths, prepend a Vietnamese
    instruction telling claude to view each file with the Read tool — headless
    `claude -p` has no image input flag, so Read is the only vision path."""
    paths = list(image_paths or [])
    if not paths:
        return message
    listing = "\n".join(f"- {p}" for p in paths)
    instruction = (
        f"Người dùng đã đính kèm {len(paths)} ảnh. Dùng tool Read để xem từng ảnh "
        f"dưới đây TRƯỚC khi trả lời (Read hiển thị nội dung ảnh):\n"
        f"{listing}"
    )
    return f"{instruction}\n\n{message}" if message else instruction


def extract_session_id(line: str) -> Optional[str]:
    stripped = line.strip()
    if not stripped:
        return None
    try:
        obj = json.loads(stripped)
    except json.JSONDecodeError:
        return None
    if isinstance(obj, dict) and isinstance(obj.get("session_id"), str):
        return obj["session_id"]
    return None


async def run_claude_stream(
    message: str,
    session_uuid: str,
    started: bool,
    owner_id: str,
    repo_root: str,
    command: Optional[List[str]] = None,
    image_paths: Optional[List[str]] = None,
) -> AsyncIterator[Tuple[str, str]]:
    """Yield ("session", id) and ("token", text) tuples from a headless claude run."""
    argv = build_claude_argv(session_uuid, started, command=command)
    env = build_env(os.environ, owner_id, repo_root)
    repo_real = os.path.realpath(repo_root)
    prompt = build_prompt(message, image_paths)
    proc = await asyncio.create_subprocess_exec(
        *argv,
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        cwd=repo_real,
        env=env,
    )
    if proc.stdin is not None:
        try:
            proc.stdin.write(prompt.encode("utf-8"))
            await proc.stdin.drain()
        except (BrokenPipeError, ConnectionResetError):
            pass
        finally:
            try:
                proc.stdin.close()
            except Exception:
                pass
    assert proc.stdout is not None
    streamed_any = False
    final_text: Optional[str] = None
    async for raw in proc.stdout:
        line = raw.decode("utf-8", errors="replace").strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(obj, dict):
            continue
        sid = obj.get("session_id")
        if isinstance(sid, str):
            yield ("session", sid)
        kind = obj.get("type")
        if kind == "stream_event":
            event = obj.get("event") or {}
            if event.get("type") == "content_block_delta":
                delta = event.get("delta") or {}
                if delta.get("type") == "text_delta" and isinstance(delta.get("text"), str):
                    streamed_any = True
                    yield ("token", delta["text"])
        elif kind == "result" and isinstance(obj.get("result"), str):
            # Assembled full text; used only if no partial deltas were emitted
            # (avoids doubling the streamed deltas).
            final_text = obj["result"]
    await proc.wait()
    if not streamed_any and final_text:
        yield ("token", final_text)
