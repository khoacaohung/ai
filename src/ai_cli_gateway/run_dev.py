"""
@explanation: EXPLANATION.md
@module: ai_cli_gateway

DEV launcher: bind loopback, single worker (the in-flight guard is in-process).
Run: python src/ai_cli_gateway/run_dev.py
"""
from __future__ import annotations

import os
import sys

# Make `ai_cli_gateway` importable when run as a script (adds the src/ dir).
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _load_env_file(path: str) -> None:
    """Load KEY=VALUE lines (e.g. bravo .env for PG_* creds) without overriding
    anything already set in the environment."""
    if not path or not os.path.isfile(path):
        return
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_env_file(os.environ.get("AI_CLI_ENV_FILE", ""))

import uvicorn  # noqa: E402

from ai_cli_gateway.app import app  # noqa: E402

if __name__ == "__main__":
    uvicorn.run(
        app,
        host=os.environ.get("AI_CLI_HOST", "127.0.0.1"),
        port=int(os.environ.get("AI_CLI_PORT", "9030")),
    )
