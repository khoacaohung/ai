"""
@explanation: ../EXPLANATION.md
@module: ai_cli_gateway
"""
import os
import sys
import tempfile
import unittest
import uuid

SRC = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, SRC)

from ai_cli_gateway import session_store as ss  # noqa: E402


class TestStableUuid(unittest.TestCase):
    def test_deterministic_and_valid(self):
        a = ss.stable_session_uuid("u1", "c1")
        b = ss.stable_session_uuid("u1", "c1")
        self.assertEqual(a, b)
        uuid.UUID(a)  # raises if not a valid UUID (required for --session-id)

    def test_differs_per_user(self):
        self.assertNotEqual(ss.stable_session_uuid("u1", "c1"), ss.stable_session_uuid("u2", "c1"))

    def test_differs_per_conversation(self):
        self.assertNotEqual(ss.stable_session_uuid("u1", "c1"), ss.stable_session_uuid("u1", "c2"))


class TestStore(unittest.TestCase):
    def test_create_then_mark_started(self):
        with tempfile.TemporaryDirectory() as d:
            store = ss.SessionStore(os.path.join(d, "s.json"))
            rec = store.get_or_create("u1", "c1", "claude")
            self.assertFalse(rec["started"])
            store.mark_started("u1", "c1", "newsid")
            rec2 = store.get_or_create("u1", "c1", "claude")
            self.assertTrue(rec2["started"])
            self.assertEqual(rec2["session_uuid"], "newsid")

    def test_per_user_isolation_same_conversation_id(self):
        with tempfile.TemporaryDirectory() as d:
            store = ss.SessionStore(os.path.join(d, "s.json"))
            a = store.get_or_create("u1", "c1", "claude")
            b = store.get_or_create("u2", "c1", "claude")
            self.assertNotEqual(a["session_uuid"], b["session_uuid"])

    def test_inflight_guard(self):
        with tempfile.TemporaryDirectory() as d:
            store = ss.SessionStore(os.path.join(d, "s.json"))
            self.assertTrue(store.try_acquire_inflight("u1", "c1"))
            self.assertFalse(store.try_acquire_inflight("u1", "c1"))
            store.release_inflight("u1", "c1")
            self.assertTrue(store.try_acquire_inflight("u1", "c1"))


if __name__ == "__main__":
    unittest.main()
