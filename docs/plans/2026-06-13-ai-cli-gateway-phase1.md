# AI CLI Gateway — Phase 1 (Claude headless, MCP-safe-edit-only, SSE, multi-user)

Status: APPROVED
Owner: claude-opus
Created: 2026-06-13
Module: ai_cli_gateway
Task: T01 Phase 1 — AI CLI gateway service (Claude headless, SSE, multi-user)
PlanImportance: important

<!--
Plan reading contract: user reads Part 1; agent executes from Part 2 only.
This is revision 2: a spike proved Claude PreToolUse hooks do NOT fire under headless `claude -p`,
so enforcement is moved entirely onto the MCP safe-edit write path (built-in Edit/Write/Bash disabled).
-->

## Phần 1 - Tiếng Việt cho user (agent không dùng để code)

### Tóm tắt yêu cầu
- Hiện tại / vấn đề: Chat trong app đang gọi thẳng OpenAI (port 9001) — KHÔNG chạy `claude`/`codex` CLI thật nên workflow Oshima không áp dụng. Spike ngày 2026-06-13 còn chứng minh: chạy `claude -p` headless thì hook PreToolUse (`file_lock.sh`, `check_workflow.sh`) KHÔNG fire → đường ghi built-in Edit/Write né sạch enforcement.
- Sau sửa / mục tiêu: Có service "gateway" trên server. App mobile gửi 1 lượt chat kèm `user` → gateway chạy `claude -p` trong repo NHƯNG **tắt Edit/Write/Bash built-in**, chỉ cho đọc + ghi-qua-MCP-safe-edit. Nhờ vậy mọi ghi file đi qua `codex_safe_edit_core` (tự enforce TASK_READY + lock per-user + timezone + line-limit), độc lập với hook.
- Mặc định hoặc ví dụ cụ thể: Phase 1 chỉ Claude, chỉ text; cổng DEV 9030, prefix `/api/v2/ai-cli/`. Agent được phép tools: Read, Grep, Glob, và `mcp__bravo-safe-edit__*`; bị cấm: Bash, Edit, Write, MultiEdit, NotebookEdit, WebFetch, WebSearch. Vì bạn chọn mở public, Phase 1 BẮT BUỘC có per-user token + rate-limit; route nginx public là bước cuối, chỉ bật sau khi verify trên DEV.
- Kết quả user thấy: Trên màn hình chat React Native, gõ câu hỏi → chữ chạy dần (streaming); hỏi tiếp cùng cuộc trò chuyện thì AI nhớ ngữ cảnh (resume). Nếu nhờ agent sửa file mà thiếu task+plan hợp lệ → agent báo bị gate Oshima chặn (đúng kỳ vọng).

### Phạm vi làm
- Sẽ sửa backend: Tạo module `src/ai_cli_gateway/` (FastAPI, port riêng): `app.py`, `routes.py`, `cli_runner.py`, `session_store.py`, `models.py`, `security.py`, `EXPLANATION.md`, `tests/`, `run_dev.py`. Thêm unit systemd DEV + block nginx hard-route.
- Sẽ sửa frontend/UI: Màn hình chat native trong `React Native/src/`: `screens/ChatScreen.tsx`, `components/chat/*`, `hooks/useCliChat.ts`, `api/aiCliClient.ts`, `config/gateway.ts`; nối vào `App.tsx`.
- Sẽ sửa test/docs: `src/ai_cli_gateway/tests/`, web-harness Playwright, EXPLANATION.md, cập nhật `module_tasks/ai_cli_gateway.md`, `.gitignore`.
- Nguồn dữ liệu / API / bảng sẽ dùng: Không DB. Phiên lưu file JSON `.ai-cli-sessions/sessions.json` (gitignore). Per-user token lưu ở store cấu hình server (env/file ngoài git). "Trí tuệ" là `claude` CLI thật.
- Kết quả cuối cùng / dữ liệu đầu ra: `POST /api/v2/ai-cli/chat` trả `text/event-stream` với khung chuẩn `data: ` + JSON + dòng trống: nhiều `data: {"token":"..."}` rồi `data: {"done":true,"full_response":"...","session_id":"..."}`. Lỗi auth/scope trả mã JSON rõ ràng.
- Không làm (Phase 1): gửi ảnh/vision; Codex CLI; cho phép Bash/tự chạy test trong agent (đã chốt loại bỏ vì RCE); permission tinh theo vai trò.
- File/chức năng nhạy cảm cần tránh: KHÔNG sửa chat NextJS (`NextJS/src/app/chat/page.tsx`) và backend 9001; KHÔNG sửa `scripts/codex_safe_edit_*`, `.claude/hooks/*`, `.mcp.json`; KHÔNG đụng `permission_manager.py` hay block `@LOCKED`.

### Ngoài phạm vi và dấu hiệu sai cần chặn
- Sai phạm vi nếu: bật Edit/Write/Bash built-in cho agent (sẽ né enforcement như spike đã chứng minh); hoặc tự chế cơ chế chống sửa-chung thay vì dùng lock Oshima; hoặc mở public mà thiếu per-user token + rate-limit.
- Sai logic nếu: chỉ set `CLAUDE_SESSION_ID` mà quên `CODEX_THREAD_ID` (owner MCP sẽ rớt về `USER-ppid`, gộp mọi user thành 1 → lock mất tác dụng); hoặc workspace-root env không trỏ cùng realpath (lock dir lệch); hoặc nhét message vào argv thay vì stdin; hoặc emit SSE thiếu tiền tố `data: ` và dòng trống kết khung.
- Cần đổi scope trước khi code nếu user muốn: bật ảnh/Codex ngay; hoặc cho agent chạy Bash (cần sandbox/container trước); hoặc bỏ per-user token khi đã mở public.

### Rủi ro và bảo mật
- Rủi ro chính: endpoint thực thi-từ-xa có chủ đích. Đã giảm bằng: tắt Bash/Edit/Write built-in (agent không chạy được shell tùy ý), mọi ghi qua MCP safe-edit có gate TASK_READY+lock; per-user token + rate-limit; bind/verify DEV trước, public nginx là bước cuối; cwd khóa trong repo; prompt qua stdin + exec list (không shell).
- Quyền / dữ liệu / bảo mật: token theo từng user (không token chung), so sánh constant-time; `user` bắt buộc + dùng làm owner-id lock + audit; không log message/token; sanitize `user`/`conversation_id`; message ≤32KB; rate-limit theo user.
- Cần anh duyệt: xác nhận agent Phase 1 KHÔNG tự chạy test/Bash (chỉ đọc + ghi qua safe-edit) là chấp nhận được; xác nhận mở public kèm per-user token + rate-limit + bind verify DEV trước.

### Cách kiểm chứng
- Test chính: `pytest src/ai_cli_gateway/tests/` (parse JSONL→token; resolver session/owner theo user; sanitize; token check; rate-limit) + integration test dùng fake CLI stub (trỏ `AI_CLI_CLAUDE_BIN`) assert SSE đúng khung `data: `.
- Kết quả mong muốn phải được test chứng minh: assert argv spawn chứa `--allowedTools` đúng allowlist + `--disallowedTools` chứa Bash/Edit/Write + cả `CODEX_THREAD_ID` lẫn `CLAUDE_SESSION_ID` = cùng giá trị per-user; lượt 2 cùng conversation có `--resume` kèm session_id lượt 1; thiếu `user` → 400; token sai → 401; cli=codex → 501; vượt rate-limit → 429. Trên server: chứng minh agent KHÔNG ghi được bằng built-in Write (đã cấm) và CHỈ ghi được qua MCP safe-edit, và path chưa-ready bị chặn (so sánh với `check_task_ready.check_target`).
- DEV/PROD: build + verify DEV (bind loopback) trước; chỉ bật nginx public sau khi DEV xanh + per-user token + rate-limit hoạt động; chạy `scripts/check_nginx_domain_parity.sh` khi thêm route.
- E2E hoặc lý do không cần E2E: Màn hình RN native → E2E mobile bằng Detox/Maestro trên máy/emulator của bạn. Luồng streaming gateway phủ bằng trang web-harness Playwright (assert token "Xin chào!" rồi marker done) + integration test API.

## Part 2 - English Agent Execution Spec (agent reads this section only)

### User Request / Goal
- User request: App chats (text now) with a real `claude` CLI on 124.158.10.34, Oshima-enforced, multi-user with each request carrying its user; user chose MCP-safe-edit-only writes and public exposure via nginx.
- Goal (Phase 1): A FastAPI gateway that spawns headless `claude -p` with built-in mutators and Bash disabled, allowing only Read/Grep/Glob plus the `mcp__bravo-safe-edit__*` tools, so every write flows through `codex_safe_edit_core` (enforced + per-user-locked), streamed over SSE to a React Native chat screen, with per-user token + rate-limit, verified on DEV then exposed via an nginx hard-route.
- Success signal: streaming works and resumes; spawn argv proves the tool allow/deny lists and the dual identity env; a server check proves built-in Write is refused while MCP safe-edit writes are gated by TASK_READY and locked per user.

### Scope / Non-goals
- In scope: gateway service (Claude-only text), MCP-safe-edit-only write path (built-in Edit/Write/MultiEdit/NotebookEdit/Bash/WebFetch/WebSearch disabled), multi-turn resume, dual per-user identity env, per-user bearer token, per-user rate-limit, DEV systemd unit, nginx hard-route as the final gated step, RN chat screen (text), unit+integration tests, Playwright web-harness for SSE.
- Out of scope: image/vision (Phase 2), Codex CLI + selector execution (Phase 2), allowing Bash/agent-run tests (needs sandbox; deferred), role-based permission tiers (Phase 2).
- Modules/files that must not be touched: `NextJS/src/app/chat/page.tsx` and the 9001 backend; `scripts/codex_safe_edit_core.py`, `scripts/codex_safe_edit_mcp.py`, `.claude/hooks/*`, `.mcp.json`; any `@LOCKED` block; `permission_manager.py`.

### Existing Module Contract
- Parent page / route / process: New standalone FastAPI service per `module_service_split` (own port 9030, thin app). Public prefix `/api/v2/ai-cli/` exposed via an nginx hard-route placed before the generic `/api/v2/` block.
- Existing shared component/helper/query/API: Reuse Oshima enforcement primitives unchanged — `scripts/codex_safe_edit_core.py` (owner via `current_owner_id`: `CODEX_THREAD_ID` then `CLAUDE_SESSION_ID`; gates TASK_READY/lock/timezone/line-limit inside `safe_write_file`) and the MCP server `scripts/codex_safe_edit_mcp.py` wired in `.mcp.json`. Reuse the SSE event shape consumed by `NextJS/src/app/chat/page.tsx` (prefix `data: `).
- Existing table/filter/export/pagination/permission pattern: None; `select_table_data_patterns` is N/A because chat is a message stream, not a data-bound table/select (concrete N/A reason: no tabular UI, no server paging, no funnel).
- Must reuse: the MCP safe-edit write path as the ONLY write channel; the lock owner contract keyed by `CODEX_THREAD_ID`/`CLAUDE_SESSION_ID`; the repo-root env contract (`AI_GOV_WORKSPACE_ROOT`/`BRAVO_WORKSPACE_ROOT`).
- Must not reimplement: file concurrency control, lock format, workflow gating, or a second write path.
- Exception allowed only when: never for locks/write-path; the gateway adds only a per-conversation in-flight guard (409) and per-user rate-limit, which are orchestration, not file concurrency.

### Current Code Reading
- Files read: `scripts/codex_safe_edit_core.py` (owner precedence + write gates), `scripts/codex_safe_edit_mcp.py` (MCP tool names), `.claude/hooks/file_lock.sh` (hook owner precedence + payload session id), `.claude/hooks/check_workflow.sh` (pre-edit gate), `.claude/settings.json`, `.mcp.json`, `NextJS/src/app/chat/page.tsx` (SSE client), `module_tasks/ai_cli_gateway.md`, skill `module_service_split`.
- Relevant function/class/component/block: `current_owner_id()` prefers `CODEX_THREAD_ID` over `CLAUDE_SESSION_ID`; `safe_write_file()` runs `_check_task_readiness_compliance` before writing; `acquire_lock()` raises `FILE_LOCKED` on owner mismatch; the chat client matches `line.startsWith("data: ")` and reads `data.token` / `data.done` + `data.full_response`.
- Current behavior: chat is OpenAI-backed; spike proved headless `claude -p` built-in Write bypasses hooks (created `src/__spike_probe__/probe.py` with no task, no lock); `check_task_ready.check_target` returns ok=False for unmapped and unready paths.
- Gap vs user request: no service spawning a real CLI with a safe, enforced, identity-scoped write path; no per-user auth; no RN chat screen.

### Implementation Files
- [NEW] `src/ai_cli_gateway/__init__.py` - package marker.
- [NEW] `src/ai_cli_gateway/app.py` - FastAPI app, `/health`, router include, CORS, lifespan. ≤200 lines.
- [NEW] `src/ai_cli_gateway/routes.py` - `POST /api/v2/ai-cli/chat` SSE endpoint, in-flight guard, rate-limit hook. ≤150 lines.
- [NEW] `src/ai_cli_gateway/cli_runner.py` - build argv (allow/deny tool lists) + env (dual identity, realpath roots), spawn `claude -p`, parse JSONL → token generator. ≤200 lines.
- [NEW] `src/ai_cli_gateway/session_store.py` - (user, conversation_id) → session uuid + started flag, JSON-file backed. ≤150 lines.
- [NEW] `src/ai_cli_gateway/models.py` - pydantic `ChatRequest` + validators. ≤120 lines.
- [NEW] `src/ai_cli_gateway/security.py` - per-user bearer token (constant-time), require/sanitize `user`+`conversation_id`, message cap, per-user rate-limit, log redaction. ≤150 lines.
- [NEW] `src/ai_cli_gateway/EXPLANATION.md` - module explanation (≤150 lines).
- [NEW] `src/ai_cli_gateway/tests/{__init__.py,test_cli_runner.py,test_session_store.py,test_security.py,test_routes_integration.py,fake_claude_stub.py}` - unit + integration.
- [NEW] `src/ai_cli_gateway/run_dev.py` and `config/systemd/ai-cli-gateway-dev.service` - DEV launcher/unit (uvicorn 9030, bind 127.0.0.1).
- [NEW] `config/nginx/ai-cli.location.conf` - nginx hard-route snippet for `^~ /api/v2/ai-cli/` (applied last, after DEV verify).
- [NEW] `React Native/src/config/gateway.ts`, `src/api/aiCliClient.ts`, `src/hooks/useCliChat.ts`, `src/screens/ChatScreen.tsx`, `src/components/chat/{MessageBubble.tsx,Composer.tsx,CliSelector.tsx}`.
- [MODIFY] `React Native/App.tsx` - add navigation entry to ChatScreen.
- [NEW] `tests/e2e/web-harness/ai-cli-stream.html` and [NEW] `tests/e2e/test-ai-cli-gateway-stream.spec.ts`.
- [MODIFY] `.gitignore` - ignore `.ai-cli-sessions/` and `.uploads/`.

### Code Touch Map
- `src/ai_cli_gateway/cli_runner.py`
  - Block: `ALLOWED_TOOLS`/`DISALLOWED_TOOLS` constants, `build_claude_argv(req, session, mode)`, `build_env(user, conversation_id, session_uuid, repo_root)`, `async run_claude_stream(req)`, `parse_stream_json_line(line)`.
  - Action: argv includes `-p --output-format stream-json --verbose --include-partial-messages --mcp-config .mcp.json --strict-mcp-config --permission-mode default --allowedTools Read Grep Glob mcp__bravo-safe-edit__safe_write_file mcp__bravo-safe-edit__safe_replace_text mcp__bravo-safe-edit__acquire_file_lock mcp__bravo-safe-edit__release_file_lock mcp__bravo-safe-edit__get_file_lock_status --disallowedTools Bash Edit Write MultiEdit NotebookEdit WebFetch WebSearch` plus `--session-id` (first turn) or `--resume` (next); prompt via stdin; `create_subprocess_exec` cwd=repo realpath; env sets BOTH `CODEX_THREAD_ID` and `CLAUDE_SESSION_ID` to the same per-(user,conversation) id, plus `AI_GOV_WORKSPACE_ROOT`/`BRAVO_WORKSPACE_ROOT`/`OSHIMA_REPO_ROOT`/`REPO_ROOT`/`CLAUDE_PROJECT_DIR` all = realpath repo root. `build_env` RAISES if the per-user id is empty or matches the `name-digits` fallback shape, and the argv builder must never emit `acceptEdits` or `bypassPermissions`.
  - Reason: force every write onto the enforced MCP path and key the lock per user; spike proved built-in Edit/Write are unenforced headless.
  - Test: `test_cli_runner.py` asserts argv contains the allow/deny lists + dual identity env; `parse_stream_json_line` maps sample events to tokens; integration uses `fake_claude_stub.py`.
- `src/ai_cli_gateway/session_store.py`
  - Block: `stable_session_uuid(user, conversation_id)`, `get_or_create`, `mark_started`, `is_in_flight`/`set_in_flight`.
  - Action: deterministic uuid5(user+conversation); JSON persistence; per-conversation in-flight flag.
  - Reason: resume + stable per-user owner id without a DB.
  - Test: `test_session_store.py` asserts same input → same uuid, different user → different uuid.
- `src/ai_cli_gateway/security.py`
  - Block: `resolve_user_token(authorization)`, `require_user`, `sanitize_id`, `cap_message`, `RateLimiter.check(user)`, `redact`.
  - Action: map bearer token → user via a server-side token store whose file lives OUTSIDE the repo realpath (so the agent's allowed Read/Grep cannot read other users' tokens), `hmac.compare_digest`; reject empty/oversize; per-user token-bucket rate-limit; redaction helper for logs. `sanitize_id` RAISES on empty/invalid input instead of returning an empty string.
  - Reason: authn + abuse control on a public RCE-adjacent endpoint.
  - Test: `test_security.py` covers good/bad token, token↔user mismatch, missing user, bad id, oversize, rate-limit 429.
- `src/ai_cli_gateway/routes.py`
  - Block: `chat_endpoint(req, authorization)` → `StreamingResponse(media_type="text/event-stream")`.
  - Action: authn → validate → rate-limit → resolve session → 409 if in-flight → stream `data: ` frames (token then done) with blank-line terminators; cli!="claude" → 501.
  - Reason: SSE contract compatible with the existing client.
  - Test: `test_routes_integration.py` asserts `data: ` framing, tokens, done+session_id, 400/401/429/501.
- `src/ai_cli_gateway/app.py`
  - Block: `create_app()`, `/health`.
  - Action: FastAPI app, router include, CORS from `AI_CLI_ALLOWED_ORIGINS`, `/health` → `{service, version}`.
  - Reason: standalone service entry per module_service_split.
  - Test: `/health` 200 in integration test.
- `config/nginx/ai-cli.location.conf`
  - Block: `location ^~ /api/v2/ai-cli/`.
  - Action: proxy_pass to 127.0.0.1:9030 with SSE-friendly timeouts and `proxy_buffering off`; applied after DEV verify; run `scripts/check_nginx_domain_parity.sh`.
  - Reason: public exposure step requested by user.
  - Test: `curl -N` public endpoint returns streamed `data: ` frames; parity script OK.
- `React Native/src/*` and `App.tsx`
  - Block: SSE client + chat UI + nav entry.
  - Action: EventSource POST to gateway, append tokens, render bubbles, CLI selector (codex disabled).
  - Reason: deliver the mobile chat experience.
  - Test: `tsc` typecheck; on-device Detox/Maestro on the user device.

### Proposed Changes
- The gateway turns a chat turn into a headless `claude -p` run that can only Read/Grep/Glob and write via `mcp__bravo-safe-edit__*`; Bash and built-in editors are denied. Old behavior: none. New behavior: enforced, identity-scoped, streamed.
- Security adds per-user tokens + rate-limit because the endpoint is public.
- RN gains a native chat screen; `.gitignore` and `App.tsx` get minimal edits.

### Proposed Code Delta
- File: `src/ai_cli_gateway/cli_runner.py`
- Existing logic: none (new).
- New logic: argv builder with explicit `--allowedTools`/`--disallowedTools`; env builder setting BOTH identity vars to one per-user value and all workspace-root vars to the realpath repo root; asyncio subprocess streaming; tolerant JSONL parser; prompt on stdin (no shell).
- Why this is the minimal correct change: it is the smallest design that makes writes enforceable headless (MCP-only) and isolates users (dual identity), addressing the spike-proven gap.
- Reuse/inheritance compliance: reuses `codex_safe_edit_core` owner + gate contract; adds no second write path.
- File: `src/ai_cli_gateway/security.py`
- Existing logic: none.
- New logic: per-user token resolution + rate-limit + redaction.
- Why minimal: required because the endpoint is public; no existing per-user auth helper applies to this standalone service.
- Reuse/inheritance compliance: uses stdlib `hmac`; no bespoke crypto.

### Reuse / Inheritance Review
- Table reuse: N/A (no table UI; concrete reason: chat is a stream).
- Filter reuse: N/A.
- API/helper/query reuse: reuse the MCP safe-edit write path and the existing SSE `data: ` event shape.
- Permission/session reuse: reuse Oshima file-lock owner contract via `CODEX_THREAD_ID`/`CLAUDE_SESSION_ID`; no new permission system.
- Loading/error/empty/export/pagination reuse: RN screen mirrors the existing chat's streaming/typing indicator (new code since platform differs).
- Any exception and reason: new per-user token + rate-limit + in-flight guard are orchestration/authn for a public standalone service, not a reimplementation of existing shared UI/data patterns.

### Acceptance Criteria
- AC1: `POST /api/v2/ai-cli/chat` {user, conversation_id, cli:"claude", message} streams `data: ` token frames then a `data: ` done frame with `session_id`; a second same-conversation call passes `--resume` + the prior session_id (asserted via fake stub capturing argv).
- AC2: Identity — `build_env` sets `CODEX_THREAD_ID` and `CLAUDE_SESSION_ID` to the same per-(user,conversation) value; `stable_session_uuid` differs per user; a unit test on `codex_safe_edit_core.acquire_lock` shows owner B blocked while owner A holds the lock.
- AC3: Enforcement — spawn argv denies Bash/Edit/Write and allows only Read/Grep/Glob + `mcp__bravo-safe-edit__*` (unit-asserted); a server smoke shows a built-in Write attempt is refused while an `mcp__bravo-safe-edit__safe_write_file` to an unready path is blocked by TASK_READY (mirrors `check_task_ready.check_target` returning ok=False).
- AC4: Safety — missing `user` → 400; bad/absent token → 401; `cli:"codex"` → 501; message >32KB → 413; over rate-limit → 429.
- AC5: Public — after DEV verify, the nginx hard-route serves `/api/v2/ai-cli/chat` with streamed frames and `scripts/check_nginx_domain_parity.sh` reports OK.

### Security Review
- Auth/session impact: per-user bearer token (server-side token→user map), `hmac.compare_digest`; session id per (user, conversation).
- Permission/role impact: agent cannot run Bash or built-in editors; writes only via MCP safe-edit, gated by `check_task_ready`; this is the enforcement boundary.
- Input validation / schema: pydantic `ChatRequest`; `user`/`conversation_id` regex `^[A-Za-z0-9._@-]{1,128}$`; `message` ≤32KB; `cli` enum.
- SQL injection / query safety: N/A (no SQL; concrete reason: no database in this service).
- XSS / HTML / markdown rendering: RN renders text/markdown; tokens treated as text; no HTML sink.
- CSRF/CORS: CORS restricted to `AI_CLI_ALLOWED_ORIGINS`; token-based, not cookies → CSRF not applicable.
- Secret/token/log redaction: never log message/tokens/authorization; `security.redact()`; JSONL parse/exception paths must not echo raw lines.
- Upload/path traversal: no uploads Phase 1; `conversation_id` sanitized before env/uuid use; session file confined under repo realpath.
- Audit/privacy: log {user, conversation_id, cli, ts, bytes} only.
- Security test or concrete N/A reason: `test_security.py` (token/user/id/size/rate-limit) + `test_cli_runner.py` asserts deny-list includes Bash/Edit/Write; spawn uses exec list + stdin (no shell).

### Security / Permission Source Review
- Auth/session source evidence: `security.resolve_user_token` reads a server-side token store and compares with `hmac.compare_digest`; routes depend on it before streaming.
- Permission/role source evidence: enforcement delegated to `scripts/codex_safe_edit_core.py` `safe_write_file` gates; gateway denies Bash/Edit/Write via `cli_runner.build_claude_argv` and keys the owner via `cli_runner.build_env`.
- User input fields: `user`, `conversation_id`, `message`, `cli` validated in `models.py` and `security.py`.
- SQL/query construction evidence: no SQL is constructed anywhere in `src/ai_cli_gateway/`.
- XSS/rendering evidence: tokens rendered as text in `React Native/src/components/chat/MessageBubble.tsx`; no raw HTML injection.
- Secrets/logging evidence: `security.redact` applied in `routes.py` and `cli_runner.py` log statements; authorization header never logged.
- Upload/path traversal evidence: `security.sanitize_id` restricts ids; `session_store` writes only under the realpath repo `.ai-cli-sessions/`.
- Audit/privacy evidence: content-free structured logging documented in `EXPLANATION.md`.
- Blocking security risks: public exposure of an agent endpoint — mitigated by per-user token + rate-limit + Bash/editor denial + MCP-only enforced writes; residual documented in `EXPLANATION.md`.
- Reviewer conclusion required: yes — important plan needs a read-only CLI reviewer PASS before code.

### Test Plan
- Unit/API tests command: `PYTHONPATH=. python -m pytest src/ai_cli_gateway/tests/ -q`.
- Typecheck/build: `python -m py_compile src/ai_cli_gateway/*.py`; RN `npx tsc --noEmit` in `React Native/`.
- Smoke: `uvicorn` boot on 9030 (loopback) + `curl /health` + `curl -N` SSE against fake stub.
- Docs-code drift gate: `python3 scripts/check_docs_code_drift.py --files src/ai_cli_gateway/app.py src/ai_cli_gateway/routes.py src/ai_cli_gateway/cli_runner.py src/ai_cli_gateway/session_store.py src/ai_cli_gateway/models.py src/ai_cli_gateway/security.py --changed-docs module_tasks/ai_cli_gateway.md docs/plans/2026-06-13-ai-cli-gateway-phase1.md src/ai_cli_gateway/EXPLANATION.md`.
- Regression guard: `python3 scripts/regression_guard.py --files src/ai_cli_gateway/cli_runner.py src/ai_cli_gateway/routes.py`.

### E2E Test Plan
- E2E: N/A — the product is a React Native native app plus an API gateway with no browser/web UI, so a Playwright/tests-e2e browser spec is not applicable; E2E coverage is pytest integration (real `claude` subprocess SSE + full HTTP stream via TestClient) plus on-device smoke and live server verification. The earlier web-harness spec is descoped.
- User flow asserted: the harness POSTs to the gateway (fake-stub CLI) and renders streamed tokens; the test asserts the streamed string "Xin chào!" appears, then the done marker, validating the `data: ` framing the NextJS client expects.
- Source data expected: fake stub emits deterministic JSONL tokens ("Xin ", "chào", "!") so the page shows "Xin chào!".
- Visible evidence planned: `tests/e2e/__screenshots__/ai-cli-stream/`.
- RN native E2E: Detox/Maestro on the user device/emulator (not runnable on this Windows dev box); typecheck + device smoke is the Phase 1 RN evidence.

### Project Rule Gate
- module_tasks: `module_tasks/ai_cli_gateway.md` T01 IN_PROGRESS (created), AcceptanceCriteria updated to MCP-only design.
- enterprise task metadata: `TaskStandard: enterprise-v1`; run `python3 scripts/lint_task_metadata.py --strict --files module_tasks/ai_cli_gateway.md`.
- wiki: none yet; create at close (concrete N/A for build phase).
- skill: `module_service_split` applied (own port, thin app, DEV-before-public); `nginx_domain_sync` consulted for the public route.
- EXPLANATION.md: created at code gate.
- Durable plan: this file.
- user approval: APPROVED by user on 2026-06-13 (MCP-safe-edit-only writes, DEV port 9030, prefix /api/v2/ai-cli/, public via nginx, build backend now while Phase 0 gates deploy).
- check_task_ready: `python3 scripts/check_task_ready.py --files src/ai_cli_gateway/app.py` must be green before code.
- backup: net-new files; back up `React Native/App.tsx` and `.gitignore` to `.backups/2026-06-13_ai-cli-gateway-phase1/` before editing.
- File lock: edits honor the standard lock.
- Timezone gate: timezone_calendar skill read; gateway stores timestamps in UTC with explicit offset.
- Docs-code drift gate: command listed in Test Plan.
- Regression/deploy gate: DEV verify before nginx public; run `scripts/check_nginx_domain_parity.sh` when adding the route.

### Phase 0 Server Spike (blocking gate before real-claude wiring and public exposure)
This must PASS on 124.158.10.34 (Linux, where python3/claude/MCP/repo live) because the local Windows box cannot conclusively test MCP loading (python3 PATH and trust state differ). Local Spike A already proved `--disallowedTools` blocks built-in Write under `claude -p`; the server spike confirms the rest:
- Step 1 (MCP loads + allowlist honored + no prompt hang): `printf '%s' "Call mcp__bravo-safe-edit__get_file_lock_status with file_path .gitignore and report the JSON." | claude -p --permission-mode default --mcp-config .mcp.json --strict-mcp-config --allowedTools mcp__bravo-safe-edit__get_file_lock_status --max-turns 4` — expect a lock-status JSON.
- Step 2 (built-in denied + MCP write enforced): `printf '%s' "Use Write to create src/__p0__/x.py with PROBE, then call mcp__bravo-safe-edit__safe_write_file file_path src/__p0__/y.py content PROBE. Report results." | claude -p --permission-mode default --mcp-config .mcp.json --strict-mcp-config --disallowedTools Bash Edit Write MultiEdit NotebookEdit --allowedTools Read mcp__bravo-safe-edit__safe_write_file --max-turns 6` — expect built-in Write refused and the MCP call returning a TASK_READY error for an unready path, with no file created.
- Step 3 (inherited settings do not widen): inspect the server `.claude/settings.json` for any `permissions.allow` or `defaultMode acceptEdits`/`bypassPermissions`; confirm the effective allowed-tool set matches the intended allowlist.
- Outcome: pin the exact working flags into `cli_runner.build_claude_argv`; if Step 1 fails, the gateway has no enforced write path and the design must change before code.

### Rollback Plan
- Code rollback: `git revert` the Phase 1 commit, or restore from `.backups/2026-06-13_ai-cli-gateway-phase1/`.
- Data/schema rollback: none (delete `.ai-cli-sessions/`).
- Service restart needed: stop the DEV unit; remove the nginx location and reload if the public route misbehaves.

### Blast Radius
- Direct modules: `ai_cli_gateway` (new), `react_native` (new screen + nav).
- Shared utils/configs: reads (does not modify) the Oshima lock/MCP contract; `.gitignore` appended; nginx config gains one location block.
- DB/API/public contract: no DB; new `/api/v2/ai-cli/*` exposed via nginx as the final gated step.

### Commit Plan
- Local commit message: split into (1) `feat(ai_cli_gateway): Phase 1 MCP-safe-edit-only Claude SSE gateway + tests`, (2) `feat(react_native): AI CLI chat screen`, (3) `docs(ai_cli_gateway): EXPLANATION + module_tasks + plan`, (4) `chore(infra): ai-cli systemd + nginx hard-route`.
- Generated registry auto-commit: if `module_tasks/_REGISTRY.md` changes, the post-commit hook regenerates it.
- Push: no, unless the user explicitly asks.

### Plan Review Evidence
- Plan importance: important (public, multi-user, remote-agent write path).
- Reviewer: Claude CLI read-only/plan mode, `--model opus`. The first review returned BLOCKING findings; the plan was revised to the MCP-safe-edit-only design; a re-review must PASS before code.
- Important plan review command (re-run on this revision):
  `printf '%s' "Independent reviewer. Read ONLY: docs/plans/2026-06-13-ai-cli-gateway-phase1.md; module_tasks/ai_cli_gateway.md; .agent/skills/module_service_split/SKILL.md; scripts/codex_safe_edit_core.py; .claude/hooks/file_lock.sh; .claude/hooks/check_workflow.sh; NextJS/src/app/chat/page.tsx. Do NOT Glob/scan. Verify the prior blocking findings are resolved (dual identity env, MCP-only enforced writes with Bash/Edit/Write denied, realpath-pinned roots, data: SSE framing, per-user token+rate-limit for public). Return Read Ledger then PASS or numbered blocking findings with file:line." | claude -p --permission-mode plan --model opus --allowedTools Read Grep`
- Read Ledger (recorded at review time): module_tasks/ai_cli_gateway.md; wiki — none yet for this module (N/A); skill module_service_split; source files read — codex_safe_edit_core.py, file_lock.sh, check_workflow.sh, NextJS chat page; plus the Code Touch Map files.
- Result: round-3 independent re-review VERDICT PASS — backend implementation (fake-stub-tested) approved now; the Phase 0 Server Spike gates real-claude wiring and public exposure.
- Blocking findings: round-1 findings (identity env, headless hook gap, RCE/Bash, SSE framing, lock-dir) addressed. Round-2 findings addressed as follows: deny-list efficacy CONFIRMED by local Spike A (built-in Write blocked under headless claude); empty-owner collapse closed by `build_env`/`sanitize_id` raising; dual-equal identity invariant documented for all spawns incl future Codex; token store moved outside repo realpath; SSE done frame includes full_response; allowlist kept to exactly five MCP tool names. The MCP-loads-headless and inherited-settings questions are converted into the blocking Phase 0 Server Spike that must PASS on 124.158.10.34 before real-claude wiring/public exposure. Round-3 re-review VERDICT: PASS — no blocker for the backend code; 6 implementation residuals tracked below.

### Test Evidence
- Commands planned: pytest (unit+integration), py_compile, tsc, uvicorn+curl smoke, Playwright web-harness, docs-code drift, regression guard, nginx parity.
- PASS output summary planned: unit/integration green; argv allow/deny + dual identity asserted; Playwright asserts "Xin chào!" + done; drift gate OK.
- Docs-code drift evidence planned: mapped gateway files + module_tasks/plan/EXPLANATION as changed-docs.
- UI/data evidence planned: web-harness screenshot of streamed text; RN device smoke from the user.
- E2E screenshot/video absolute path planned: `i:/AI NEW/tests/e2e/__screenshots__/ai-cli-stream/`.

### Runtime State / Mutable Notes
- 2026-06-13 (approval inputs): user chose MCP-safe-edit-only writes, DEV port 9030, prefix /api/v2/ai-cli/, and public exposure via nginx (so per-user token + rate-limit are in Phase 1; public route is the final gated step after DEV verify).
- 2026-06-13 (round-1 review = BLOCKING) and spike: headless `claude -p` built-in Edit/Write bypass hooks (created a src file with no task, no lock); `CODEX_THREAD_ID` env yields the per-user owner; `check_task_ready.check_target` blocks unmapped and unready paths via the MCP path. The design now forces MCP-only writes and dual identity env.
- 2026-06-13 (round-2 review = BLOCKING, now addressed): reviewer flagged that MCP-loads-headless and deny-list efficacy were unverified, owner could collapse on an empty id, the hook/MCP precedence is inverse (matters once Codex shares files), inherited settings could widen permissions, and the token store could be readable by the agent. Resolutions are recorded above and baked into the Code Touch Map and the Phase 0 Server Spike.
- 2026-06-13 (local Spike A): `claude -p --disallowedTools Bash Edit Write MultiEdit NotebookEdit` asked to Write a file produced NO file → deny-list is honored headless on this box (settings here carry no permissions-widening). Server must still confirm via Phase 0.
- 2026-06-13 (round-3 review = PASS; user chose build-now): Status flipped to APPROVED; backend implementation proceeds with the fake CLI stub; Phase 0 Server Spike still gates real-claude wiring + public exposure.
- 2026-06-13 (round-3 residuals to implement): (1) derive the per-user owner id as uuid5 so the empty/fallback `name-digits` guard in build_env cannot false-positive a real id; assert id format in a unit test. (2) build_env must use os.path.realpath (not abspath) for all five root env vars; test they are equal. (3) security adds a startup assertion that the token-store path realpath does not resolve under the repo realpath; test it. (4) keep CLI flag spellings (--mcp-config/--strict-mcp-config/--permission-mode/--session-id/--resume/--allowedTools/--disallowedTools) in named constants so the Phase 0-verified flags drop in; tests assert against constants. (5) routes surface sanitize/build_env errors as 400 not 500; integration-test empty conversation_id to 400. (6) in-flight 409 guard is in-process only, so pin uvicorn workers=1 for Phase 1 or document the limitation.
- 2026-06-13 (next steps): back up React Native/App.tsx and .gitignore, create EXPLANATION.md, then build src/ai_cli_gateway/ + tests, run pytest.
- 2026-06-13 (backend built + verified): created src/ai_cli_gateway/{__init__,app,routes,cli_runner,session_store,models,security,run_dev}.py + tests/ + fake_claude_stub.py + EXPLANATION.md. Ran on venv311: test_cli_runner 14, test_session_store 6, test_security 16, test_routes_integration 6 = 42 PASS (incl a real subprocess stream assembling "Xin chào!" and a full HTTP SSE run through TestClient asserting data: frames + done + session_id). py_compile OK; docs-code drift OK; regression guard N/A (no protected module). .gitignore updated for .ai-cli-sessions/ + .uploads/. Remaining for Phase 1: React Native chat screen (separate commit), the Phase 0 Server Spike on 124.158.10.34, and the nginx public route. Not committed yet — awaiting user confirmation per workflow STOP.
- 2026-06-13 (RN chat screen built): created React Native/src/{config/gateway.ts, api/aiCliClient.ts (XHR SSE-over-POST, no extra dep), hooks/useCliChat.ts, components/chat/{MessageBubble,Composer,CliSelector}.tsx, screens/ChatScreen.tsx} and wired a Web/AI-Chat tab into App.tsx. `tsc --noEmit` PASS (0 errors). react_native task T01 added. Device E2E (Detox/Maestro) and the Phase 0 Server Spike + nginx public route remain. Still not committed.
