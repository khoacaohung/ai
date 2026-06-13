"""
@explanation: EXPLANATION.md
@module: ai_cli_gateway

Pure RFC 6238 TOTP (HMAC-SHA1, 30s step, 6 digits) + an admin enroll CLI.
`verify` does NO store I/O so it is unit-testable against published RFC vectors;
anti-replay (single-use per step) lives in auth_store and is applied by the route.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import struct
import sys
from typing import List, Optional

TOTP_STEP = 30
TOTP_DIGITS = 6
ISSUER = "AICLI"
_B32_ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567"


def random_base32(length: int = 32) -> str:
    """A cryptographically random base32 secret (secrets-grade, no padding)."""
    return "".join(secrets.choice(_B32_ALPHABET) for _ in range(length))


def _pad_b32(secret: str) -> str:
    cleaned = secret.strip().replace(" ", "").upper()
    return cleaned + ("=" * ((-len(cleaned)) % 8))


def step_for_time(for_time: float) -> int:
    return int(for_time // TOTP_STEP)


def _hotp(secret_b32: str, counter: int) -> str:
    key = base64.b32decode(_pad_b32(secret_b32))
    digest = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    code_int = struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF
    return str(code_int % (10 ** TOTP_DIGITS)).zfill(TOTP_DIGITS)


def totp(secret_b32: str, for_time: float) -> str:
    """The TOTP code for the step containing for_time (epoch seconds)."""
    return _hotp(secret_b32, step_for_time(for_time))


def _is_6_ascii_digits(code) -> bool:
    return isinstance(code, str) and len(code) == 6 and all("0" <= c <= "9" for c in code)


def verify(secret_b32: str, code: str, for_time: float, window: int = 1) -> Optional[int]:
    """Return the matched step (int) or None. PURE: no store I/O.

    Rejects unless `code` is exactly 6 ASCII digits (before any HMAC work).
    Compares all candidate steps in [base-window, base+window] with constant-time
    compare and does NOT early-return, so timing is uniform across the window.
    """
    if not _is_6_ascii_digits(code):
        return None
    base = step_for_time(for_time)
    matched: Optional[int] = None
    for step in range(base - window, base + window + 1):
        candidate = _hotp(secret_b32, step)
        if hmac.compare_digest(candidate, code):
            matched = step
    return matched


def build_otpauth_uri(user: str, secret_b32: str, issuer: str = ISSUER) -> str:
    from urllib.parse import quote
    label = quote(f"{issuer}:{user}")
    return (
        f"otpauth://totp/{label}?secret={secret_b32}&issuer={quote(issuer)}"
        f"&algorithm=SHA1&digits={TOTP_DIGITS}&period={TOTP_STEP}"
    )


def _ascii_qr(data: str) -> Optional[str]:
    try:
        import io
        import qrcode  # optional dependency
    except Exception:
        return None
    qr = qrcode.QRCode(border=1)
    qr.add_data(data)
    qr.make(fit=True)
    buf = io.StringIO()
    qr.print_ascii(out=buf)
    return buf.getvalue()


def main(argv: List[str]) -> int:
    """Admin: `shared [--new]` prints the ONE team QR; `enroll <email>` is legacy
    per-user (login uses the shared secret + an auth-role email check)."""
    from . import auth_store

    if argv and argv[0] == "shared":
        secret = auth_store.get_shared_secret()
        if secret is None or "--new" in argv:
            secret = random_base32()
            auth_store.set_shared_secret(secret)
            print("Generated NEW shared TOTP secret (everyone scans this one QR).")
        else:
            print("Existing shared TOTP secret (pass --new to rotate it).")
        uri = build_otpauth_uri("shared", secret)
        print(f"Shared secret: {secret}")
        print(f"otpauth URI: {uri}")
        qr = _ascii_qr(uri)
        print(qr if qr else "(pip install qrcode to render an ASCII QR)")
        return 0

    if len(argv) < 2 or argv[0] != "enroll":
        print("usage: python -m ai_cli_gateway.auth_totp shared [--new]  |  enroll <email>")
        return 2
    user = argv[1]
    import asyncio

    from . import user_directory

    if not asyncio.run(user_directory.email_is_authorized(user)):
        print(f"Refusing to enroll '{user}': not an enabled auth-role user (ocrm_auth_user). "
              "Set AI_CLI_DIRECTORY_DISABLED=1 only for local testing without the DB.")
        return 3
    secret = random_base32()
    auth_store.set_secret(user, secret)
    uri = build_otpauth_uri(user, secret)
    print(f"Enrolled user: {user}")
    print(f"otpauth URI: {uri}")
    qr = _ascii_qr(uri)
    print(qr if qr else "(pip install qrcode to render an ASCII QR; otherwise paste the URI into your authenticator app)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
