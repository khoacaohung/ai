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

import uvicorn  # noqa: E402

from ai_cli_gateway.app import app  # noqa: E402

if __name__ == "__main__":
    uvicorn.run(
        app,
        host=os.environ.get("AI_CLI_HOST", "127.0.0.1"),
        port=int(os.environ.get("AI_CLI_PORT", "9030")),
    )
