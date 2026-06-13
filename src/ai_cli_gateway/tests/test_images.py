"""
@explanation: ../EXPLANATION.md
@module: ai_cli_gateway

T05 image intake: validate_images decode/caps (fail-closed), the image-only
message relaxation, build_prompt Read-instruction injection, _persist_images
write + per-turn dir, and an integration turn proving the temp dir is cleaned up
after the response (even if the subprocess can't spawn in this loop).
"""
import base64
import os
import shutil
import sys
import tempfile
import unittest

SRC = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, SRC)

from ai_cli_gateway import cli_runner, models, security as sec  # noqa: E402

# 1x1 transparent PNG.
_PNG_BYTES = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAAC0lEQVR42mNk+P+/HgAFhAJ/wlseKgAAAABJRU5ErkJggg=="
)


def _png_url() -> str:
    return "data:image/png;base64," + base64.b64encode(_PNG_BYTES).decode("ascii")


def _jpeg_url() -> str:
    return "data:image/jpeg;base64," + base64.b64encode(_PNG_BYTES).decode("ascii")


class TestValidateImages(unittest.TestCase):
    def test_none_is_empty(self):
        self.assertEqual(sec.validate_images(None), [])

    def test_empty_list(self):
        self.assertEqual(sec.validate_images([]), [])

    def test_valid_png(self):
        out = sec.validate_images([_png_url()])
        self.assertEqual(len(out), 1)
        ext, raw = out[0]
        self.assertEqual(ext, "png")
        self.assertEqual(raw, _PNG_BYTES)

    def test_jpeg_maps_to_jpg(self):
        out = sec.validate_images([_jpeg_url()])
        self.assertEqual(out[0][0], "jpg")

    def test_not_a_list_400(self):
        with self.assertRaises(sec.GatewayError) as ctx:
            sec.validate_images(_png_url())  # a bare string, not a list
        self.assertEqual(ctx.exception.status, 400)

    def test_too_many_400(self):
        with self.assertRaises(sec.GatewayError) as ctx:
            sec.validate_images([_png_url()] * (sec.MAX_IMAGES + 1))
        self.assertEqual(ctx.exception.status, 400)

    def test_non_data_url_400(self):
        with self.assertRaises(sec.GatewayError) as ctx:
            sec.validate_images(["hello world"])
        self.assertEqual(ctx.exception.status, 400)

    def test_unsupported_type_400(self):
        with self.assertRaises(sec.GatewayError) as ctx:
            sec.validate_images(["data:image/tiff;base64," + base64.b64encode(_PNG_BYTES).decode()])
        self.assertEqual(ctx.exception.status, 400)

    def test_bad_base64_400(self):
        with self.assertRaises(sec.GatewayError) as ctx:
            sec.validate_images(["data:image/png;base64,!!!not-base64!!!"])
        self.assertEqual(ctx.exception.status, 400)

    def test_oversize_413(self):
        big = base64.b64encode(b"\x00" * (sec.MAX_IMAGE_BYTES + 1)).decode("ascii")
        with self.assertRaises(sec.GatewayError) as ctx:
            sec.validate_images(["data:image/png;base64," + big])
        self.assertEqual(ctx.exception.status, 413)


class TestCapMessageAllowEmpty(unittest.TestCase):
    def test_empty_rejected_by_default(self):
        with self.assertRaises(sec.GatewayError):
            sec.cap_message("")

    def test_empty_allowed_for_image_turn(self):
        self.assertEqual(sec.cap_message("", allow_empty=True), "")
        self.assertEqual(sec.cap_message(None, allow_empty=True), "")

    def test_size_cap_still_applies_when_allow_empty(self):
        with self.assertRaises(sec.GatewayError) as ctx:
            sec.cap_message("x" * (sec.MAX_MESSAGE_BYTES + 1), allow_empty=True)
        self.assertEqual(ctx.exception.status, 413)


class TestModelImages(unittest.TestCase):
    def test_request_carries_decoded_images(self):
        req = models.ChatRequest.from_payload(
            {"user": "alice", "conversation_id": "c1", "message": "what is this?", "images": [_png_url()]},
            "alice",
        )
        self.assertEqual(len(req.images), 1)
        self.assertEqual(req.images[0][0], "png")

    def test_image_only_turn_allows_empty_message(self):
        req = models.ChatRequest.from_payload(
            {"user": "alice", "conversation_id": "c1", "images": [_png_url()]}, "alice")
        self.assertEqual(req.message, "")
        self.assertEqual(len(req.images), 1)

    def test_text_only_unchanged(self):
        req = models.ChatRequest.from_payload(
            {"user": "alice", "conversation_id": "c1", "message": "hi"}, "alice")
        self.assertEqual(req.images, [])


class TestBuildPrompt(unittest.TestCase):
    def test_no_images_returns_message(self):
        self.assertEqual(cli_runner.build_prompt("hello", None), "hello")
        self.assertEqual(cli_runner.build_prompt("hello", []), "hello")

    def test_with_paths_injects_read_instruction(self):
        prompt = cli_runner.build_prompt("Tổng tiền?", ["/repo/.ai-cli-uploads/x/0.png", "/repo/.ai-cli-uploads/x/1.jpg"])
        self.assertIn("Read", prompt)
        self.assertIn("/repo/.ai-cli-uploads/x/0.png", prompt)
        self.assertIn("/repo/.ai-cli-uploads/x/1.jpg", prompt)
        self.assertIn("Tổng tiền?", prompt)

    def test_image_only_no_message(self):
        prompt = cli_runner.build_prompt("", ["/repo/.ai-cli-uploads/x/0.png"])
        self.assertIn("Read", prompt)
        self.assertIn("0.png", prompt)


class TestPersistImages(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def test_no_images_returns_none(self):
        from ai_cli_gateway import routes
        turn_dir, paths = routes._persist_images(self.root, [])
        self.assertIsNone(turn_dir)
        self.assertEqual(paths, [])

    def test_writes_files_under_upload_dir(self):
        from ai_cli_gateway import routes
        turn_dir, paths = routes._persist_images(self.root, [("png", _PNG_BYTES), ("jpg", _PNG_BYTES)])
        self.assertTrue(turn_dir and os.path.isdir(turn_dir))
        self.assertIn(routes.UPLOAD_DIR_NAME, turn_dir)
        self.assertEqual(len(paths), 2)
        for path in paths:
            self.assertTrue(os.path.isfile(path))
        with open(paths[0], "rb") as handle:
            self.assertEqual(handle.read(), _PNG_BYTES)
        # Cleanup mirrors the route's finally block.
        shutil.rmtree(turn_dir, ignore_errors=True)
        self.assertFalse(os.path.isdir(turn_dir))


# ---- Integration: image turn cleans up its temp dir ----
_HAVE_FASTAPI = False
_IMPORT_ERROR = ""
try:
    import json as _json

    os.environ.setdefault("AI_CLI_AUTH_DIR", tempfile.mkdtemp())
    os.environ.setdefault("AI_CLI_SESSION_STORE", os.path.join(tempfile.mkdtemp(), "sessions.json"))
    os.environ["AI_CLI_RATE_MAX"] = "1000"
    os.environ["AI_CLI_DIRECTORY_DISABLED"] = "1"
    _STUB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fake_claude_stub.py")
    os.environ["AI_CLI_CLAUDE_BIN"] = _json.dumps([sys.executable, _STUB])

    from fastapi.testclient import TestClient
    from ai_cli_gateway import auth_store, auth_totp
    from ai_cli_gateway.app import app

    _HAVE_FASTAPI = True
except Exception as exc:  # pragma: no cover
    _IMPORT_ERROR = repr(exc)

SECRET = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"
CHAT = "/api/v2/ai-cli/chat"
LOGIN = "/api/v2/ai-cli/auth/login"


@unittest.skipUnless(_HAVE_FASTAPI, "fastapi/httpx not installed: " + _IMPORT_ERROR)
class TestChatImagesCleanup(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        os.environ["AI_CLI_AUTH_DIR"] = self.tmp
        # Isolate uploads under a throwaway repo root so we never touch the real repo.
        self.repo = tempfile.mkdtemp()
        os.environ["OSHIMA_REPO_ROOT"] = self.repo
        auth_store.set_shared_secret(SECRET)
        self.client = TestClient(app)

    def tearDown(self):
        os.environ.pop("OSHIMA_REPO_ROOT", None)
        shutil.rmtree(self.tmp, ignore_errors=True)
        shutil.rmtree(self.repo, ignore_errors=True)

    def _token(self):
        code = auth_totp.totp(SECRET, auth_store.now_epoch())
        return self.client.post(LOGIN, json={"user": "alice", "code": code}).json()["token"]

    def test_image_turn_accepted_and_cleaned_up(self):
        token = self._token()
        resp = self.client.post(
            CHAT,
            json={"user": "alice", "conversation_id": "ci", "message": "what is this?", "images": [_png_url()]},
            headers={"Authorization": f"Bearer {token}"},
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn("data: ", resp.text)
        # The per-turn upload dir must not survive the response (cleaned in finally),
        # whether or not the subprocess could spawn in this TestClient loop.
        leftover = os.path.join(self.repo, ".ai-cli-uploads")
        if os.path.isdir(leftover):
            self.assertEqual(os.listdir(leftover), [], "per-turn image dir should be removed")

    def test_bad_image_rejected_400(self):
        token = self._token()
        resp = self.client.post(
            CHAT,
            json={"user": "alice", "conversation_id": "cj", "message": "hi", "images": ["not-a-data-url"]},
            headers={"Authorization": f"Bearer {token}"},
        )
        self.assertEqual(resp.status_code, 400)


if __name__ == "__main__":
    unittest.main()
