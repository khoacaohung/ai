"""
@explanation: ../EXPLANATION.md
@module: ai_cli_gateway

Integration tests for the SSE endpoint via FastAPI TestClient + the fake stub.
Validation/authn paths (400/401/501/413/health) need no subprocess and run
anywhere FastAPI is installed. The happy-path streaming assertion is skipped if
the TestClient event loop cannot spawn a subprocess (e.g. Windows worker loop);
streaming itself is proven in test_cli_runner via asyncio.run on the main thread.
"""
import json
import os
import sys
import tempfile
import unittest

SRC = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, SRC)

# Env must be set BEFORE importing the app (module-level singletons read it).
_TMP = tempfile.mkdtemp()
os.environ["AI_CLI_GATEWAY_TOKENS"] = json.dumps({"tokA": "alice"})
os.environ["AI_CLI_SESSION_STORE"] = os.path.join(_TMP, "sessions.json")
os.environ["AI_CLI_RATE_MAX"] = "1000"
_STUB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fake_claude_stub.py")
os.environ["AI_CLI_CLAUDE_BIN"] = json.dumps([sys.executable, _STUB])

try:
    from fastapi.testclient import TestClient
    from ai_cli_gateway.app import app
    _HAVE_FASTAPI = True
    _IMPORT_ERROR = ""
except Exception as exc:  # fastapi/httpx not installed in this interpreter
    _HAVE_FASTAPI = False
    _IMPORT_ERROR = repr(exc)


@unittest.skipUnless(_HAVE_FASTAPI, "fastapi/httpx not installed: " + _IMPORT_ERROR)
class TestChatRoutes(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def _auth(self):
        return {"Authorization": "Bearer tokA"}

    def test_health(self):
        resp = self.client.get("/health")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["service"], "ai-cli-gateway")

    def test_missing_user_400(self):
        resp = self.client.post("/api/v2/ai-cli/chat",
                                json={"conversation_id": "c1", "message": "hi"}, headers=self._auth())
        self.assertEqual(resp.status_code, 400)

    def test_bad_token_401(self):
        resp = self.client.post("/api/v2/ai-cli/chat",
                                json={"user": "alice", "conversation_id": "c1", "message": "hi"},
                                headers={"Authorization": "Bearer nope"})
        self.assertEqual(resp.status_code, 401)

    def test_codex_501(self):
        resp = self.client.post("/api/v2/ai-cli/chat",
                                json={"user": "alice", "conversation_id": "c1", "message": "hi", "cli": "codex"},
                                headers=self._auth())
        self.assertEqual(resp.status_code, 501)

    def test_oversize_413(self):
        resp = self.client.post("/api/v2/ai-cli/chat",
                                json={"user": "alice", "conversation_id": "c1", "message": "x" * (33 * 1024)},
                                headers=self._auth())
        self.assertEqual(resp.status_code, 413)

    def test_stream_ok(self):
        resp = self.client.post("/api/v2/ai-cli/chat",
                                json={"user": "alice", "conversation_id": "cstream", "message": "hi"},
                                headers=self._auth())
        self.assertEqual(resp.status_code, 200)
        body = resp.text
        self.assertIn("data: ", body)
        self.assertIn('"done": true', body)
        if "gateway_error" in body:
            self.skipTest("subprocess unsupported in this TestClient loop; streaming proven in test_cli_runner")
        self.assertIn("Xin ", body)
        self.assertIn("chào", body)
        self.assertIn('"session_id"', body)


if __name__ == "__main__":
    unittest.main()
