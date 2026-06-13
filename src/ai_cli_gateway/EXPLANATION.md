# ai_cli_gateway

## Mục đích
Gateway HTTP (FastAPI) cho phép app (React Native) chat với `claude` CLI THẬT chạy trong thư mục repo trên server, có enforcement Oshima. Phase 1: chỉ Claude, chỉ text, stream SSE, đa người dùng.

## Quyết định thiết kế phi hiển nhiên
- **Spike 2026-06-13 chứng minh: hook PreToolUse KHÔNG fire dưới `claude -p` headless** → đường ghi built-in (Edit/Write) né enforcement. Vì vậy gateway **cấm Bash/Edit/Write/MultiEdit/NotebookEdit và chỉ cho Read/Grep/Glob + `mcp__bravo-safe-edit__*`**. Mọi ghi file đi qua MCP safe-edit (`scripts/codex_safe_edit_core.py`), nơi TASK_READY + lock + timezone + line-limit tự enforce, độc lập với hook.
- **Định danh per-user:** set CẢ `CODEX_THREAD_ID` lẫn `CLAUDE_SESSION_ID` = cùng 1 UUID per-(user, conversation). MCP core ưu tiên `CODEX_THREAD_ID`, hook `file_lock.sh` ưu tiên `CLAUDE_SESSION_ID` (thứ tự ngược nhau) → đặt bằng nhau để cả 2 đường khóa cùng owner. `build_env` raise nếu id rỗng/đúng dạng fallback `name-digits` (kẻo gộp mọi user về `USER-ppid`).
- **Workspace root** ghim bằng `os.path.realpath` cho cả 5 biến (`AI_GOV_WORKSPACE_ROOT`/`BRAVO_WORKSPACE_ROOT`/`OSHIMA_REPO_ROOT`/`REPO_ROOT`/`CLAUDE_PROJECT_DIR`) để MCP và hook hash CÙNG `.file-locks`.
- **Token store phải nằm NGOÀI repo** (agent có Read/Grep → đọc trộm token người khác nếu để trong repo). `assert_token_store_outside_repo` kiểm tra lúc khởi động.
- **Prompt đẩy qua stdin**, spawn bằng exec dạng list (không shell) → chặn injection.
- **Tuân thủ Oshima ở chế độ headless (T03):** hook enforcement (`enforce-module-read`, `check_workflow`…) KHÔNG fire dưới `claude -p`, và central control `~/.oshima → agent_control.py prompt` cho agent `claude` chỉ chạy `check-due-reminders.sh` (nhắc nhở), KHÔNG mang steering "đọc module" — cơ chế ép-đọc-module thật là **PreToolUse block**, vốn không chạy headless. Vì vậy gateway bù bằng `--append-system-prompt` (hằng `OSHIMA_STEERING`) mang đúng thứ tự đọc `CLAUDE.md → module_tasks/<module>.md → wiki/skill → EXPLANATION.md → source`, và pin `--model` (`AI_CLI_CLAUDE_MODEL`, mặc định `opus`) khớp IDE. Tắt steering bằng `AI_CLI_OSHIMA_INJECT=0`. ĐIỀU KIỆN CẦN: repo trên server phải được provision (CLAUDE.md + module_tasks + `.oshima-workflow/` marker qua `oshima-workflow/install.sh`); nếu repo trống governance thì steering vô nghĩa vì không có module để đọc.
- **SSE** dùng khung `data: ` + dòng trống, khớp client NextJS hiện có; frame `done` luôn kèm `full_response` và `session_id`.
- **Đọc dữ liệu read-only an toàn (T04):** agent CODE-only không trả lời được câu hỏi dữ liệu (giá/tồn) và từng fallback in nguyên psql + mật khẩu đọc được từ source. Giải pháp: MCP `data_read_mcp.py` bọc executor read-only sẵn có (`mattermost_price_stock_tools.run_price_stock_lookup` qua FastAPI nội bộ) — credentials nằm server-side, agent KHÔNG bao giờ nhận. Hai chốt: (1) `TOOLS` là allow-list read-only CỨNG (không walk registry → không lộ handler ghi); (2) credential firewall FAIL-CLOSED trên mọi output (match DSN/PGPASSWORD → trả lỗi, không stream). Tool gated bởi `AI_CLI_DATA_TOOLS` (mặc định on); `--strict-mcp-config` chỉ chọn MCP server nạp, quyền tool nằm ở `--allowedTools`. CẢNH BÁO: Read KHÔNG sandbox theo cwd → mọi secret còn trong file đọc được vẫn lộ NGOÀI MCP; vì vậy precondition là rotate + gỡ hard-code secret ra env trước khi smoke.

## Logic Flow
1. Input: `POST /api/v2/ai-cli/chat` body `{user, conversation_id, message, cli}` + header `Authorization: Bearer <token>`.
2. Process: resolve token→user (401); user phải khớp body.user (403); validate/sanitize (400/413/501); rate-limit (429); resolve UUID phiên per-(user,conv); 409 nếu conversation đang chạy; spawn `claude -p` (allow/deny tools, dual identity, cwd=repo realpath); parse JSONL → token.
3. Output: stream `data: {"token":...}` … `data: {"done":true,"full_response":...,"session_id":...}`.

## Files & trách nhiệm
| File | Chức năng |
|------|-----------|
| `app.py` | FastAPI app, `/health`, CORS, include router, startup assert token-store |
| `routes.py` | `POST /api/v2/ai-cli/chat` (SSE), in-flight 409 |
| `cli_runner.py` | build argv (allow/deny + session flags + model + steering + data-tool allow-list) + env (dual id, realpath), spawn, parse JSONL |
| `data_read_mcp.py` | MCP stdio read-only data tools (price/stock) bọc executor server-side; static read-only TOOLS + credential firewall fail-closed |
| `session_store.py` | UUID phiên per-(user,conv), resume, in-flight |
| `models.py` | `ChatRequest` + validate (400/413/501) |
| `security.py` | token→user, sanitize, cap, rate-limit, redact, assert token-store ngoài repo |
| `run_dev.py` | chạy uvicorn 127.0.0.1:9030 (workers=1) |
| `tests/` | unit (unittest) + integration (fake CLI stub) |

## Gotchas / Edge cases
- `cli_runner.run_claude_stream` CHỈ stream partial `content_block_delta`; KHÔNG emit message `assistant` cuối (trùng deltas → gấp đôi text). Fallback `result` chỉ khi không có delta nào.
- `--session-id` yêu cầu UUID hợp lệ → dùng `uuid5` (bare) làm session id, cũng là owner-id.
- In-flight guard chỉ in-process → Phase 1 chạy `workers=1`.
- Codex CLI, public nginx: Phase 2/3. Phase-0 Server Spike (xác minh MCP nạp được + settings không nới quyền) phải PASS trên 124.158.10.34 trước khi nối claude thật + mở public.
- **Gửi ảnh (T05):** headless `claude -p` KHÔNG có flag ảnh / `--input-format` ảnh → đường vision DUY NHẤT là tool `Read` (Read hiển thị PNG/JPG cho model). Client gửi `images` = mảng `data:image/*;base64` (≤4, nén ≤1024px); `security.validate_images` decode + cap (400/413, fail-closed); `routes._persist_images` ghi ra `.ai-cli-uploads/<uuid4>/<i>.<ext>` TRONG repo (Read chỉ đọc trong cwd) rồi `cli_runner.build_prompt` chèn câu "dùng Read xem: <path>" trước message. **Bắt buộc** xoá thư mục ở `finally` (kể cả client abort) — vì agent có Read/Grep, file trong repo là cửa rò; tên uuid4 + xoá-ngay thu hẹp cửa sổ. KHÔNG log nội dung/đường dẫn ảnh.
- `AI_CLI_CLAUDE_BIN`: ghi đè lệnh claude (chuỗi, hoặc JSON list cho test stub). Mặc định `claude`.

## Auth (Phase 2 — TOTP)
- Đăng nhập bằng **mã 6 số RFC 6238** (Google/Microsoft Authenticator). `auth_totp.verify` là hàm THUẦN (test bằng RFC vectors), trả về step khớp; anti-replay (single-use/step) do `auth_store.accept_step` (compare-and-set) làm ở route.
- `POST /api/v2/ai-cli/auth/login {user, code}` → cấp **session token** (`secrets.token_urlsafe(32)`, TTL có floor 300s/ceiling 24h, mặc định 12h). `/chat` validate session token O(1); **token tĩnh Phase 1 đã bỏ hẳn**.
- Chống brute-force: lockout 5 lần/5 phút theo **IP và (IP,user)**, ghi cả khi user không tồn tại; login trả **401 "invalid login" đồng dạng** cho unknown/sai/replay (không lộ user); `validate_session` check hết hạn mỗi lần gọi.
- **OTP DÙNG CHUNG (shared)**: chỉ 1 secret TOTP cho cả nhóm (`auth_store.get/set_shared_secret`; tạo/in QR chung: `python -m ai_cli_gateway.auth_totp shared [--new]`). Login = email hợp lệ (directory) + đúng mã từ secret chung; anti-replay vẫn theo từng email. Lệnh `enroll <email>` (secret per-user) là legacy, login không dùng tới.
- **Đăng nhập bằng EMAIL**: chỉ chấp nhận email khớp bảng auth-role `ocrm_auth_user` (enabled, not deleted) qua `user_directory.email_is_authorized` (asyncpg read-only, **fail-closed**; `AI_CLI_DIRECTORY_DISABLED=1` chỉ để test local không DB). PG đọc từ env (`run_dev` nạp `AI_CLI_ENV_FILE`=bravo `.env`). `enroll <email>` cũng validate email trước khi tạo secret. Login = directory-valid AND enrolled AND TOTP hợp lệ.
- Secret + session lưu **NGOÀI repo** `~/.ai-cli-gateway/` (`AI_CLI_AUTH_DIR`), file chmod 600 + dir 700 (no-op trên Windows → assert realpath-ngoài-repo là chốt chính). Enroll: `python -m ai_cli_gateway.auth_totp enroll <user>` (admin, in QR otpauth).

## Changelog
| Ngày | Thay đổi |
|------|----------|
| 2026-06-13 | Tạo module — Phase 1 gateway Claude headless, MCP-safe-edit-only, SSE, đa người dùng |
| 2026-06-13 | Phase 2 — TOTP login (RFC6238) + session token + store ngoài repo + lockout; bỏ token tĩnh. 54 unit/integration tests PASS |
| 2026-06-13 | T03 — App tuân thủ Oshima: root cause = repo `AI NEW` trên server trống governance (install.sh --check toàn RED) → provision qua installer; gateway bù headless bằng `--append-system-prompt` (OSHIMA_STEERING) + pin `--model opus`. 62 tests PASS |
| 2026-06-13 | T05 — Gửi ảnh: `ChatRequest.images` (data URL base64) → `validate_images` (decode+cap) → file tạm `.ai-cli-uploads/<uuid4>/` trong repo → `build_prompt` chèn chỉ dẫn Read → xoá ở `finally`. Vision qua tool Read (headless không có flag ảnh). |
| 2026-06-13 | T04 — Read-only data MCP (`data_read_mcp.py`): agent gọi tool đọc giá/tồn qua executor server-side, không psql/credentials; static read-only TOOLS + credential firewall fail-closed; gated `AI_CLI_DATA_TOOLS`. Code+unit test xong (95 tests PASS); deploy/smoke chờ precondition AC4 (rotate secret). |
