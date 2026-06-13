"""
@explanation: ../EXPLANATION.md
@module: ai_cli_gateway
Phase 2: resolve_user_from_token now validates a session token via auth_store
(static token map removed). Sanitize/cap/rate-limit/model validation unchanged.
"""
import os
import shutil
import sys
import tempfile
import unittest

SRC = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, SRC)

from ai_cli_gateway import auth_store, models, security as sec  # noqa: E402


class TestSanitizeAndCap(unittest.TestCase):
    def test_sanitize_ok(self):
        self.assertEqual(sec.sanitize_id("alice@x.com", "user"), "alice@x.com")

    def test_sanitize_empty_400(self):
        with self.assertRaises(sec.GatewayError) as ctx:
            sec.sanitize_id("", "user")
        self.assertEqual(ctx.exception.status, 400)

    def test_cap_oversize_413(self):
        with self.assertRaises(sec.GatewayError) as ctx:
            sec.cap_message("x" * (sec.MAX_MESSAGE_BYTES + 1))
        self.assertEqual(ctx.exception.status, 413)

    def test_cap_empty_400(self):
        with self.assertRaises(sec.GatewayError) as ctx:
            sec.cap_message("")
        self.assertEqual(ctx.exception.status, 400)


class TestSessionToken(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        os.environ["AI_CLI_AUTH_DIR"] = self.tmp

    def tearDown(self):
        os.environ.pop("AI_CLI_AUTH_DIR", None)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_valid_session_resolves(self):
        token, _ = auth_store.create_session("alice")
        self.assertEqual(sec.resolve_user_from_token(f"Bearer {token}"), "alice")

    def test_invalid_token_401(self):
        with self.assertRaises(sec.GatewayError) as ctx:
            sec.resolve_user_from_token("Bearer not-a-real-token")
        self.assertEqual(ctx.exception.status, 401)

    def test_missing_header_401(self):
        with self.assertRaises(sec.GatewayError) as ctx:
            sec.resolve_user_from_token(None)
        self.assertEqual(ctx.exception.status, 401)


class TestRateLimiter(unittest.TestCase):
    def test_exceed_429(self):
        rl = sec.RateLimiter(max_requests=2, window_seconds=60)
        rl.check("u", now=100.0)
        rl.check("u", now=101.0)
        with self.assertRaises(sec.GatewayError) as ctx:
            rl.check("u", now=102.0)
        self.assertEqual(ctx.exception.status, 429)

    def test_window_resets(self):
        rl = sec.RateLimiter(max_requests=1, window_seconds=10)
        rl.check("u", now=100.0)
        rl.check("u", now=111.0)  # outside window -> allowed


class TestModelValidation(unittest.TestCase):
    def test_user_mismatch_403(self):
        with self.assertRaises(sec.GatewayError) as ctx:
            models.ChatRequest.from_payload(
                {"user": "bob", "conversation_id": "c1", "message": "hi"}, token_user="alice")
        self.assertEqual(ctx.exception.status, 403)

    def test_codex_501(self):
        with self.assertRaises(sec.GatewayError) as ctx:
            models.ChatRequest.from_payload(
                {"user": "alice", "conversation_id": "c1", "message": "hi", "cli": "codex"}, "alice")
        self.assertEqual(ctx.exception.status, 501)

    def test_ok(self):
        req = models.ChatRequest.from_payload(
            {"user": "alice", "conversation_id": "c1", "message": "hi"}, "alice")
        self.assertEqual(req.user, "alice")
        self.assertEqual(req.cli, "claude")


if __name__ == "__main__":
    unittest.main()
