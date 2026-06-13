"""
@explanation: EXPLANATION.md
@module: ai_cli_gateway

Per-(user, conversation) session mapping. The session id is a deterministic
uuid5 so it (a) is a valid value for `claude --session-id` and (b) is reused as
the per-user lock owner id. Pure stdlib; JSON-file backed; UTC timestamps.
"""
from __future__ import annotations

import json
import os
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Optional

# Fixed namespace so the same (user, conversation) always maps to the same id.
NAMESPACE = uuid.UUID("6f6e2d61-6963-6c69-6761-746577617930")
_SEP = "\x1f"


def _key(user: str, conversation_id: str) -> str:
    return f"{user}{_SEP}{conversation_id}"


def stable_session_uuid(user: str, conversation_id: str) -> str:
    """Deterministic, valid-UUID session id for a (user, conversation)."""
    return str(uuid.uuid5(NAMESPACE, _key(user, conversation_id)))


def _utc_now_iso() -> str:
    # Timezone policy: persist instants in UTC with an explicit offset.
    return datetime.now(timezone.utc).isoformat()


class SessionStore:
    def __init__(self, path: str) -> None:
        self.path = Path(path)
        self._lock = threading.Lock()
        self._inflight: set = set()

    def _load(self) -> Dict[str, dict]:
        if not self.path.is_file():
            return {}
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}

    def _save(self, data: Dict[str, dict]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(self.path.name + ".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, self.path)

    def get_or_create(self, user: str, conversation_id: str, cli: str) -> dict:
        key = _key(user, conversation_id)
        with self._lock:
            data = self._load()
            rec = data.get(key)
            if rec is None:
                rec = {
                    "session_uuid": stable_session_uuid(user, conversation_id),
                    "user": user,
                    "cli": cli,
                    "started": False,
                    "created_at": _utc_now_iso(),
                    "last_at": _utc_now_iso(),
                }
                data[key] = rec
                self._save(data)
            return dict(rec)

    def mark_started(self, user: str, conversation_id: str, session_uuid: str) -> None:
        key = _key(user, conversation_id)
        with self._lock:
            data = self._load()
            rec = data.get(key)
            if rec is not None:
                rec["started"] = True
                rec["session_uuid"] = session_uuid
                rec["last_at"] = _utc_now_iso()
                data[key] = rec
                self._save(data)

    # In-flight guard: in-process only, so Phase 1 must run uvicorn workers=1.
    def try_acquire_inflight(self, user: str, conversation_id: str) -> bool:
        key = _key(user, conversation_id)
        with self._lock:
            if key in self._inflight:
                return False
            self._inflight.add(key)
            return True

    def release_inflight(self, user: str, conversation_id: str) -> None:
        with self._lock:
            self._inflight.discard(_key(user, conversation_id))
