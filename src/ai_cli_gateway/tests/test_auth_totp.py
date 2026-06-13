"""
@explanation: ../EXPLANATION.md
@module: ai_cli_gateway
RFC 6238 TOTP correctness via the published SHA-1 test vectors (6-digit slice),
plus window + bad-code + matched-step behavior. Pure: no store, runs anywhere.
"""
import os
import sys
import unittest

SRC = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, SRC)

from ai_cli_gateway import auth_totp as at  # noqa: E402

# RFC 6238 SHA-1 seed "12345678901234567890" in base32; 6-digit = last 6 of the
# published 8-digit values.
SECRET = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"
VECTORS = [
    (59, "287082"),
    (1111111109, "081804"),
    (1111111111, "050471"),
    (1234567890, "005924"),
    (2000000000, "279037"),
    (20000000000, "353130"),
]


class TestRfc6238(unittest.TestCase):
    def test_published_vectors(self):
        for ts, expected in VECTORS:
            self.assertEqual(at.totp(SECRET, ts), expected, f"ts={ts}")

    def test_verify_returns_matched_step(self):
        ts = 1111111111
        self.assertEqual(at.verify(SECRET, "050471", ts), at.step_for_time(ts))

    def test_verify_window_neighbor(self):
        ts = 1111111111
        prev_code = at.totp(SECRET, ts - at.TOTP_STEP)
        self.assertEqual(at.verify(SECRET, prev_code, ts, window=1), at.step_for_time(ts - at.TOTP_STEP))
        self.assertIsNone(at.verify(SECRET, prev_code, ts, window=0))

    def test_verify_rejects_bad_code(self):
        self.assertIsNone(at.verify(SECRET, "12345", 59))      # 5 digits
        self.assertIsNone(at.verify(SECRET, "1234567", 59))    # 7 digits
        self.assertIsNone(at.verify(SECRET, "abcdef", 59))     # non-digit
        self.assertIsNone(at.verify(SECRET, "000000", 59))     # wrong code

    def test_otpauth_uri(self):
        uri = at.build_otpauth_uri("alice", "ABC234")
        self.assertIn("otpauth://totp/", uri)
        self.assertIn("secret=ABC234", uri)
        self.assertIn("issuer=AICLI", uri)

    def test_random_base32(self):
        s = at.random_base32()
        self.assertEqual(len(s), 32)
        self.assertTrue(all(c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567" for c in s))


if __name__ == "__main__":
    unittest.main()
