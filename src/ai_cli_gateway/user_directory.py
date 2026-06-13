"""
@explanation: EXPLANATION.md
@module: ai_cli_gateway

Validate a login email against the server's auth-role user table
(`ocrm_auth_user`, synced from OCRM). Read-only asyncpg query, fail-closed: if
the directory is required but unreachable/unconfigured, authorization is denied.
Local dev/tests with no DB set AI_CLI_DIRECTORY_DISABLED=1 to bypass.
"""
from __future__ import annotations

import os
from typing import Any, Dict


def directory_disabled() -> bool:
    return os.environ.get("AI_CLI_DIRECTORY_DISABLED") == "1"


def _pg_params() -> Dict[str, Any]:
    return {
        "host": os.environ.get("PG_HOST", "localhost"),
        "port": int(os.environ.get("PG_PORT", "5432")),
        "database": os.environ.get("PG_DATABASE"),
        "user": os.environ.get("PG_USER"),
        "password": os.environ.get("PG_PASSWORD"),
    }


async def email_is_authorized(email: str) -> bool:
    """True only if `email` matches an enabled, non-deleted ocrm_auth_user
    (by email or name). Fail-closed on any misconfig/DB error."""
    if directory_disabled():
        return True  # explicit dev/test bypass (no bravo DB available locally)
    if not email or not os.environ.get("PG_DATABASE"):
        return False  # directory required but not configured -> deny
    try:
        import asyncpg
    except Exception:
        return False
    conn = None
    try:
        conn = await asyncpg.connect(**_pg_params())
        found = await conn.fetchval(
            "SELECT 1 FROM ocrm_auth_user "
            "WHERE (LOWER(email) = LOWER($1) OR LOWER(name) = LOWER($1)) "
            "AND enabled = TRUE AND is_deleted = FALSE LIMIT 1",
            email,
        )
        return found is not None
    except Exception:
        return False  # fail-closed on connection/query error
    finally:
        if conn is not None:
            try:
                await conn.close()
            except Exception:
                pass
