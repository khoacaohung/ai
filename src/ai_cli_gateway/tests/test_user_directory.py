"""
@explanation: ../EXPLANATION.md
@module: ai_cli_gateway
Directory bypass + fail-closed paths (real DB validation is verified on server).
"""
import asyncio
import os
import sys
import unittest

SRC = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, SRC)

from ai_cli_gateway import user_directory as ud  # noqa: E402


class TestDirectory(unittest.TestCase):
    def tearDown(self):
        os.environ.pop("AI_CLI_DIRECTORY_DISABLED", None)
        os.environ.pop("PG_DATABASE", None)

    def test_disabled_bypass_allows(self):
        os.environ["AI_CLI_DIRECTORY_DISABLED"] = "1"
        self.assertTrue(asyncio.run(ud.email_is_authorized("anyone@x.com")))

    def test_fail_closed_when_required_but_unconfigured(self):
        os.environ.pop("AI_CLI_DIRECTORY_DISABLED", None)
        os.environ.pop("PG_DATABASE", None)
        self.assertFalse(asyncio.run(ud.email_is_authorized("x@oshima.vn")))

    def test_empty_email_denied(self):
        os.environ.pop("AI_CLI_DIRECTORY_DISABLED", None)
        self.assertFalse(asyncio.run(ud.email_is_authorized("")))


if __name__ == "__main__":
    unittest.main()
