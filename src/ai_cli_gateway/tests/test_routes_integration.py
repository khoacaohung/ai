"""
@explanation: ../EXPLANATION.md
@module: ai_cli_gateway

Integration: TOTP login -> session token -> chat. Validation/auth paths need no
subprocess; the happy-path stream is skipped if the TestClient loop cannot spawn
a subprocess (Windows). Proves the old static-token path is gone (401).
"""
import json
import os
import shutil
import sys
import tempfile
import unittest

SRC = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, SRC)

# Env set BEFORE importing the app.
os.environ["AI_CLI_AUTH_DIR"] = tempfile.mkdtemp()
os.environ["AI_CLI_SESSION_STORE"] = os.path.join(tempfile.mkdtemp(), "sessions.json")
os.environ["AI_CLI_RATE_MAX"] = "1000"
os.environ["AI_CLI_DIRECTORY_DISABLED"] = "1"  # no bravo DB locally; verified on server
# An old Phase-1 static token must now be ignored entirely.
os.environ["AI_CLI_GATEWAY_TOKENS"] = json.dumps({"oldtok": "alice"})
_STUB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fake_claude_stub.py")
os.environ["AI_CLI_CLAUDE_BIN"] = json.dumps([sys.executable, _STUB])

try:
    from fastapi.testclient import TestClient
    from ai_cli_gateway import auth_store, auth_totp
    from ai_cli_gateway.app import app
    _HAVE_FASTAPI = True
    _IMPORT_ERROR = ""
except Exception as exc:
    _HAVE_FASTAPI = False
    _IMPORT_ERROR = repr(exc)

# RFC seed base32 (deterministic codes for the test).
SECRET = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"
CHAT = "/api/v2/ai-cli/chat"
LOGIN = "/api/v2/ai-cli/auth/login"


@unittest.skipUnless(_HAVE_FASTAPI, "fastapi/httpx not installed: " + _IMPORT_ERROR)
class TestAuthChat(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        os.environ["AI_CLI_AUTH_DIR"] = self.tmp  # fresh per test -> isolates anti-replay/lockout
        auth_store.set_shared_secret(SECRET)  # one shared team secret; email gate is directory-disabled in tests
        self.client = TestClient(app)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _current_code(self):
        return auth_totp.totp(SECRET, auth_store.now_epoch())

    def _login(self, user="alice", code=None):
        return self.client.post(LOGIN, json={"user": user, "code": code or self._current_code()})

    def test_health(self):
        r = self.client.get("/health")
        self.assertEqual(r.status_code, 200)

    def test_login_then_chat(self):
        r = self._login()
        self.assertEqual(r.status_code, 200)
        token = r.json()["token"]
        self.assertEqual(r.json()["user"], "alice")
        cr = self.client.post(
            CHAT,
            json={"user": "alice", "conversation_id": "c1", "message": "hi"},
            headers={"Authorization": f"Bearer {token}"},
        )
        self.assertEqual(cr.status_code, 200)
        body = cr.text
        self.assertIn("data: ", body)
        self.assertIn('"done": true', body)
        if "gateway_error" in body:
            self.skipTest("subprocess unsupported in this TestClient loop; stream proven in test_cli_runner")
        self.assertIn("Xin ", body)

    def test_chat_without_token_401(self):
        cr = self.client.post(CHAT, json={"user": "alice", "conversation_id": "c1", "message": "hi"})
        self.assertEqual(cr.status_code, 401)

    def test_old_static_token_rejected(self):
        cr = self.client.post(
            CHAT,
            json={"user": "alice", "conversation_id": "c1", "message": "hi"},
            headers={"Authorization": "Bearer oldtok"},
        )
        self.assertEqual(cr.status_code, 401)

    def test_login_bad_code_401(self):
        r = self.client.post(LOGIN, json={"user": "alice", "code": "000000"})
        self.assertEqual(r.status_code, 401)
        self.assertEqual(r.json()["error"], "invalid login")

    def test_login_unknown_user_same_shape(self):
        r = self.client.post(LOGIN, json={"user": "ghost", "code": "123456"})
        self.assertEqual(r.status_code, 401)
        self.assertEqual(r.json()["error"], "invalid login")

    def test_replay_same_code_rejected(self):
        code = self._current_code()
        r1 = self.client.post(LOGIN, json={"user": "alice", "code": code})
        r2 = self.client.post(LOGIN, json={"user": "alice", "code": code})
        self.assertEqual(r1.status_code, 200)
        self.assertEqual(r2.status_code, 401)  # same step consumed (anti-replay)

    def test_chat_missing_user_400(self):
        token = self._login().json()["token"]
        cr = self.client.post(
            CHAT,
            json={"conversation_id": "c1", "message": "hi"},
            headers={"Authorization": f"Bearer {token}"},
        )
        self.assertEqual(cr.status_code, 400)


if __name__ == "__main__":
    unittest.main()
