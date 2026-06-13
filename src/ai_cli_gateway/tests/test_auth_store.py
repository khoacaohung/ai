"""
@explanation: ../EXPLANATION.md
@module: ai_cli_gateway
Store: secrets, anti-replay accept_step, lockout (persists across disk reload),
session create/validate/expire, TTL bounds, outside-repo assert.
"""
import json
import os
import shutil
import sys
import tempfile
import unittest

SRC = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, SRC)

from ai_cli_gateway import auth_store as st  # noqa: E402


class TestStore(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        os.environ["AI_CLI_AUTH_DIR"] = self.tmp

    def tearDown(self):
        os.environ.pop("AI_CLI_AUTH_DIR", None)
        os.environ.pop("AI_CLI_SESSION_TTL", None)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_secret_roundtrip(self):
        st.set_secret("u", "SECRET32")
        self.assertEqual(st.get_secret("u"), "SECRET32")
        self.assertIsNone(st.get_secret("nobody"))

    def test_shared_secret(self):
        self.assertIsNone(st.get_shared_secret())
        st.set_shared_secret("SHARED32SECRETVALUE")
        self.assertEqual(st.get_shared_secret(), "SHARED32SECRETVALUE")

    def test_accept_step_anti_replay(self):
        self.assertTrue(st.accept_step("u", 100))
        self.assertFalse(st.accept_step("u", 100))  # same step = replay
        self.assertFalse(st.accept_step("u", 99))   # older step
        self.assertTrue(st.accept_step("u", 101))   # newer step advances

    def test_lockout_after_max(self):
        for _ in range(st.LOCKOUT_MAX):
            st.record_login_attempt("1.2.3.4", "u")
        self.assertTrue(st.is_locked("1.2.3.4", "u"))
        self.assertFalse(st.is_locked("9.9.9.9", "other"))

    def test_lockout_persists_across_reload(self):
        for _ in range(st.LOCKOUT_MAX):
            st.record_login_attempt("1.2.3.4", "u")
        # auth_store reads the file on each call, so a fresh call == a reload.
        self.assertTrue(st.is_locked("1.2.3.4", "u"))
        self.assertTrue(os.path.isfile(os.path.join(self.tmp, "state.json")))

    def test_session_roundtrip(self):
        token, ttl = st.create_session("u")
        self.assertGreater(ttl, 0)
        self.assertEqual(st.validate_session(token), "u")
        self.assertIsNone(st.validate_session("bogus"))
        self.assertIsNone(st.validate_session(""))

    def test_session_expired(self):
        token, _ = st.create_session("u")
        path = os.path.join(self.tmp, "sessions.json")
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        data[token]["expires_at"] = 0  # force-expire
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(data, fh)
        self.assertIsNone(st.validate_session(token))

    def test_ttl_bounds_fail_closed(self):
        os.environ["AI_CLI_SESSION_TTL"] = "0"
        self.assertEqual(st.session_ttl(), st.DEFAULT_TTL)
        os.environ["AI_CLI_SESSION_TTL"] = "abc"
        self.assertEqual(st.session_ttl(), st.DEFAULT_TTL)
        os.environ["AI_CLI_SESSION_TTL"] = "999999999"  # over ceiling
        self.assertEqual(st.session_ttl(), st.DEFAULT_TTL)
        os.environ["AI_CLI_SESSION_TTL"] = "3600"
        self.assertEqual(st.session_ttl(), 3600)

    def test_assert_outside_repo(self):
        # tmp (system temp) is outside the repo cwd -> ok.
        st.assert_outside_repo(os.getcwd())
        os.environ["AI_CLI_AUTH_DIR"] = os.path.join(os.getcwd(), "sub_under_repo")
        with self.assertRaises(RuntimeError):
            st.assert_outside_repo(os.getcwd())
        os.environ["AI_CLI_AUTH_DIR"] = self.tmp


if __name__ == "__main__":
    unittest.main()
