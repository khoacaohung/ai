"""
@explanation: EXPLANATION.md
@module: ai_cli_gateway

File-backed auth store OUTSIDE the repo (default ~/.ai-cli-gateway): TOTP secrets,
sessions, anti-replay last_step, and login-attempt lockout. Atomic temp+rename
writes under a process lock (the gateway runs uvicorn workers=1). Times are
timezone-aware UTC epoch seconds.
"""
from __future__ import annotations

import json
import os
import secrets
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, Tuple

_LOCK = threading.RLock()

SESSION_TTL_FLOOR = 300
SESSION_TTL_CEILING = 24 * 3600
DEFAULT_TTL = 12 * 3600
LOCKOUT_MAX = 5
LOCKOUT_WINDOW = 300


def now_epoch() -> float:
    return datetime.now(timezone.utc).timestamp()


def auth_dir() -> Path:
    raw = os.environ.get("AI_CLI_AUTH_DIR")
    return Path(raw) if raw else (Path.home() / ".ai-cli-gateway")


def session_ttl() -> int:
    raw = os.environ.get("AI_CLI_SESSION_TTL")
    if not raw or not raw.strip():
        return DEFAULT_TTL
    try:
        value = int(raw)
    except ValueError:
        return DEFAULT_TTL  # fail-closed to a safe default
    if value < SESSION_TTL_FLOOR or value > SESSION_TTL_CEILING:
        return DEFAULT_TTL
    return value


def _ensure_dir() -> Path:
    directory = auth_dir()
    directory.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(directory, 0o700)  # no-op on win32; realpath-outside-repo is the win guard
    except OSError:
        pass
    return directory


def _read(name: str) -> dict:
    path = _ensure_dir() / name
    if not path.is_file():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def _write(name: str, data: dict) -> None:
    path = _ensure_dir() / name
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    os.replace(tmp, path)


# --- TOTP secrets ---
def set_secret(user: str, secret_b32: str) -> None:
    with _LOCK:
        data = _read("totp.json")
        data[user] = secret_b32
        _write("totp.json", data)


def get_secret(user: str) -> Optional[str]:
    with _LOCK:
        return _read("totp.json").get(user)


# One shared TOTP secret for the whole team (one QR). Login then only requires a
# valid auth-role email + a correct code from this shared secret.
SHARED_KEY = "__shared_totp__"


def set_shared_secret(secret_b32: str) -> None:
    set_secret(SHARED_KEY, secret_b32)


def get_shared_secret() -> Optional[str]:
    return get_secret(SHARED_KEY)


# --- anti-replay: single-use per step ---
def accept_step(user: str, matched_step: int) -> bool:
    with _LOCK:
        data = _read("state.json")
        steps = data.get("last_step", {})
        last = steps.get(user)
        if last is not None and matched_step <= int(last):
            return False
        steps[user] = int(matched_step)
        data["last_step"] = steps
        _write("state.json", data)
        return True


# --- lockout: keyed by ip AND (ip,user); recorded even for unknown users ---
def _attempt_keys(ip: str, user: str):
    return (f"ip:{ip}", f"ipuser:{ip}|{user}")


def record_login_attempt(ip: str, user: str) -> None:
    with _LOCK:
        data = _read("state.json")
        attempts = data.get("attempts", {})
        cutoff = now_epoch() - LOCKOUT_WINDOW
        for key in _attempt_keys(ip, user):
            recent = [t for t in attempts.get(key, []) if t >= cutoff]
            recent.append(now_epoch())
            attempts[key] = recent
        data["attempts"] = attempts
        _write("state.json", data)


def is_locked(ip: str, user: str) -> bool:
    with _LOCK:
        attempts = _read("state.json").get("attempts", {})
        cutoff = now_epoch() - LOCKOUT_WINDOW
        for key in _attempt_keys(ip, user):
            if len([t for t in attempts.get(key, []) if t >= cutoff]) >= LOCKOUT_MAX:
                return True
        return False


# --- sessions ---
def create_session(user: str) -> Tuple[str, int]:
    ttl = session_ttl()
    token = secrets.token_urlsafe(32)
    with _LOCK:
        data = _read("sessions.json")
        data[token] = {"user": user, "expires_at": now_epoch() + ttl}
        _write("sessions.json", data)
    return token, ttl


def validate_session(token: str) -> Optional[str]:
    if not token:
        return None
    with _LOCK:
        record = _read("sessions.json").get(token)
    if not record:
        return None
    if now_epoch() >= float(record.get("expires_at", 0)):
        return None
    return record.get("user")


def purge_expired() -> None:
    with _LOCK:
        data = _read("sessions.json")
        now = now_epoch()
        kept = {t: r for t, r in data.items() if float(r.get("expires_at", 0)) > now}
        if len(kept) != len(data):
            _write("sessions.json", kept)


def assert_outside_repo(repo_root: str) -> None:
    repo_real = Path(os.path.realpath(repo_root))
    store_real = Path(os.path.realpath(str(auth_dir())))
    try:
        store_real.relative_to(repo_real)
    except ValueError:
        return  # good: outside the repo
    raise RuntimeError(f"AI_CLI_AUTH_DIR must be OUTSIDE the repo ({store_real} under {repo_real})")
