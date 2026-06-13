"""
@explanation: ../EXPLANATION.md
@module: ai_cli_gateway
"""
import json
import os
import sys
import tempfile
import unittest

SRC = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, SRC)

from ai_cli_gateway import models, security as sec  # noqa: E402


class TestSanitizeAndCap(unittest.TestCase):
    def test_sanitize_ok(self):
        self.assertEqual(sec.sanitize_id("alice@x.com", "user"), "alice@x.com")

    def test_sanitize_empty_400(self):
        with self.assertRaises(sec.GatewayError) as ctx:
            sec.sanitize_id("", "user")
        self.assertEqual(ctx.exception.status, 400)

    def test_sanitize_bad_chars_400(self):
        with self.assertRaises(sec.GatewayError):
            sec.sanitize_id("has space", "conversation_id")

    def test_cap_oversize_413(self):
        with self.assertRaises(sec.GatewayError) as ctx:
            sec.cap_message("x" * (sec.MAX_MESSAGE_BYTES + 1))
        self.assertEqual(ctx.exception.status, 413)

    def test_cap_empty_400(self):
        with self.assertRaises(sec.GatewayError) as ctx:
            sec.cap_message("")
        self.assertEqual(ctx.exception.status, 400)


class TestToken(unittest.TestCase):
    def setUp(self):
        os.environ["AI_CLI_GATEWAY_TOKENS"] = json.dumps({"tokA": "alice", "tokB": "bob"})

    def tearDown(self):
        os.environ.pop("AI_CLI_GATEWAY_TOKENS", None)

    def test_good_token(self):
        self.assertEqual(sec.resolve_user_from_token("Bearer tokA"), "alice")

    def test_bad_token_401(self):
        with self.assertRaises(sec.GatewayError) as ctx:
            sec.resolve_user_from_token("Bearer nope")
        self.assertEqual(ctx.exception.status, 401)

    def test_missing_token_401(self):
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


class TestTokenStoreLocation(unittest.TestCase):
    def test_inside_repo_raises(self):
        with tempfile.TemporaryDirectory() as repo:
            inside = os.path.join(repo, "tok.json")
            with open(inside, "w") as fh:
                fh.write("{}")
            os.environ["AI_CLI_TOKEN_STORE"] = inside
            try:
                with self.assertRaises(RuntimeError):
                    sec.assert_token_store_outside_repo(repo)
            finally:
                os.environ.pop("AI_CLI_TOKEN_STORE", None)

    def test_outside_ok(self):
        with tempfile.TemporaryDirectory() as repo, tempfile.TemporaryDirectory() as other:
            outside = os.path.join(other, "tok.json")
            with open(outside, "w") as fh:
                fh.write("{}")
            os.environ["AI_CLI_TOKEN_STORE"] = outside
            try:
                sec.assert_token_store_outside_repo(repo)  # must not raise
            finally:
                os.environ.pop("AI_CLI_TOKEN_STORE", None)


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

    def test_unknown_cli_400(self):
        with self.assertRaises(sec.GatewayError) as ctx:
            models.ChatRequest.from_payload(
                {"user": "alice", "conversation_id": "c1", "message": "hi", "cli": "gpt"}, "alice")
        self.assertEqual(ctx.exception.status, 400)

    def test_ok(self):
        req = models.ChatRequest.from_payload(
            {"user": "alice", "conversation_id": "c1", "message": "hi"}, "alice")
        self.assertEqual(req.user, "alice")
        self.assertEqual(req.cli, "claude")


if __name__ == "__main__":
    unittest.main()
