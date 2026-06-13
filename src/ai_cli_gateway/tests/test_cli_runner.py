"""
@explanation: ../EXPLANATION.md
@module: ai_cli_gateway
Unit tests for argv/env builders, JSONL parsing, and a real streaming run
against the fake stub (asyncio.run on the main thread => Proactor on Windows).
"""
import asyncio
import json
import os
import sys
import unittest
import uuid

SRC = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, SRC)

from ai_cli_gateway import cli_runner  # noqa: E402

VALID_UUID = "11111111-1111-1111-1111-111111111111"


class TestArgv(unittest.TestCase):
    def test_allow_and_deny_lists_present(self):
        argv = cli_runner.build_claude_argv(VALID_UUID, started=False, command=["claude"])
        self.assertIn("--allowedTools", argv)
        self.assertIn("--disallowedTools", argv)
        for tool in cli_runner.ALLOWED_TOOLS:
            self.assertIn(tool, argv)
        for denied in ("Bash", "Edit", "Write", "MultiEdit", "NotebookEdit"):
            self.assertIn(denied, argv)
        self.assertIn("--session-id", argv)
        self.assertIn(VALID_UUID, argv)
        self.assertNotIn("--resume", argv)

    def test_no_forbidden_permission_flags(self):
        argv = cli_runner.build_claude_argv(VALID_UUID, started=False, command=["claude"])
        self.assertNotIn("acceptEdits", argv)
        self.assertNotIn("bypassPermissions", argv)

    def test_resume_when_started(self):
        argv = cli_runner.build_claude_argv(VALID_UUID, started=True, command=["claude"])
        self.assertIn("--resume", argv)
        self.assertNotIn("--session-id", argv)

    def test_mcp_flags_pinned(self):
        argv = cli_runner.build_claude_argv(VALID_UUID, started=False, command=["claude"])
        for flag in ("--mcp-config", ".mcp.json", "--strict-mcp-config", "--permission-mode", "default"):
            self.assertIn(flag, argv)

    def test_model_pinned_default_opus(self):
        os.environ.pop(cli_runner.MODEL_ENV, None)
        argv = cli_runner.build_claude_argv(VALID_UUID, started=False, command=["claude"])
        self.assertIn("--model", argv)
        self.assertEqual(argv[argv.index("--model") + 1], "opus")

    def test_model_env_override(self):
        os.environ[cli_runner.MODEL_ENV] = "sonnet"
        try:
            argv = cli_runner.build_claude_argv(VALID_UUID, started=False, command=["claude"])
            self.assertEqual(argv[argv.index("--model") + 1], "sonnet")
        finally:
            os.environ.pop(cli_runner.MODEL_ENV, None)

    def test_oshima_steering_appended_by_default(self):
        os.environ.pop(cli_runner.OSHIMA_INJECT_ENV, None)
        argv = cli_runner.build_claude_argv(VALID_UUID, started=False, command=["claude"])
        self.assertIn("--append-system-prompt", argv)
        steering = argv[argv.index("--append-system-prompt") + 1]
        self.assertTrue(steering)
        self.assertIn("module_tasks", steering)

    def test_oshima_steering_disabled_by_env(self):
        os.environ[cli_runner.OSHIMA_INJECT_ENV] = "0"
        try:
            argv = cli_runner.build_claude_argv(VALID_UUID, started=False, command=["claude"])
            self.assertNotIn("--append-system-prompt", argv)
            # Disabling steering must never widen tool permissions.
            for tool in cli_runner.ALLOWED_TOOLS:
                self.assertIn(tool, argv)
            self.assertNotIn("acceptEdits", argv)
            self.assertNotIn("bypassPermissions", argv)
        finally:
            os.environ.pop(cli_runner.OSHIMA_INJECT_ENV, None)

    def test_data_tool_in_allowed_list_by_default(self):
        os.environ.pop(cli_runner.DATA_TOOLS_ENV, None)
        argv = cli_runner.build_claude_argv(VALID_UUID, started=False, command=["claude"])
        for name in cli_runner.DATA_TOOL_NAMES:
            self.assertIn(name, argv)

    def test_data_tools_disabled_by_env(self):
        os.environ[cli_runner.DATA_TOOLS_ENV] = "0"
        try:
            argv = cli_runner.build_claude_argv(VALID_UUID, started=False, command=["claude"])
            for name in cli_runner.DATA_TOOL_NAMES:
                self.assertNotIn(name, argv)
            # Disabling data tools must not widen or narrow the safe-edit allow-list,
            # and must never grant a bypass.
            for tool in cli_runner.ALLOWED_TOOLS:
                self.assertIn(tool, argv)
            self.assertNotIn("acceptEdits", argv)
            self.assertNotIn("bypassPermissions", argv)
            self.assertIn("Bash", argv)  # still in --disallowedTools
        finally:
            os.environ.pop(cli_runner.DATA_TOOLS_ENV, None)


class TestEnv(unittest.TestCase):
    def test_dual_identity_and_realpath(self):
        env = cli_runner.build_env({"PATH": "x"}, VALID_UUID, ".")
        self.assertEqual(env["CODEX_THREAD_ID"], VALID_UUID)
        self.assertEqual(env["CLAUDE_SESSION_ID"], VALID_UUID)
        repo_real = os.path.realpath(".")
        for var in cli_runner.WORKSPACE_ENV_VARS:
            self.assertEqual(env[var], repo_real)

    def test_raises_on_empty_owner(self):
        with self.assertRaises(ValueError):
            cli_runner.build_env({}, "", ".")

    def test_raises_on_fallback_shape(self):
        # Mirrors codex_safe_edit_core fallback "USER-ppid".
        with self.assertRaises(ValueError):
            cli_runner.build_env({}, "deployuser-12345", ".")

    def test_real_uuid_not_rejected(self):
        sid = str(uuid.uuid5(uuid.NAMESPACE_DNS, "alice:c1"))
        env = cli_runner.build_env({}, sid, ".")
        self.assertEqual(env["CODEX_THREAD_ID"], sid)


class TestParse(unittest.TestCase):
    def test_stream_event_delta(self):
        line = json.dumps({"type": "stream_event", "event": {
            "type": "content_block_delta", "delta": {"type": "text_delta", "text": "Hi"}}})
        self.assertEqual(cli_runner.parse_stream_json_line(line), "Hi")

    def test_assistant_fallback(self):
        line = json.dumps({"type": "assistant", "message": {"content": [{"type": "text", "text": "Yo"}]}})
        self.assertEqual(cli_runner.parse_stream_json_line(line), "Yo")

    def test_non_token_lines(self):
        self.assertIsNone(cli_runner.parse_stream_json_line("not json"))
        self.assertIsNone(cli_runner.parse_stream_json_line(json.dumps({"type": "result", "session_id": "x"})))

    def test_extract_session_id(self):
        line = json.dumps({"type": "system", "subtype": "init", "session_id": "abc"})
        self.assertEqual(cli_runner.extract_session_id(line), "abc")

    def test_command_from_json_env(self):
        os.environ["AI_CLI_CLAUDE_BIN"] = json.dumps(["python", "stub.py"])
        try:
            self.assertEqual(cli_runner.claude_command(), ["python", "stub.py"])
        finally:
            os.environ.pop("AI_CLI_CLAUDE_BIN", None)


class TestStreamAgainstStub(unittest.TestCase):
    def test_tokens_stream_from_stub(self):
        stub = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fake_claude_stub.py")
        command = [sys.executable, stub]

        async def collect():
            out = []
            async for kind, value in cli_runner.run_claude_stream(
                "hello", VALID_UUID, False, VALID_UUID, ".", command=command,
            ):
                out.append((kind, value))
            return out

        result = asyncio.run(collect())
        tokens = [v for k, v in result if k == "token"]
        self.assertEqual("".join(tokens), "Xin chào!")
        self.assertTrue([v for k, v in result if k == "session"])


if __name__ == "__main__":
    unittest.main()
