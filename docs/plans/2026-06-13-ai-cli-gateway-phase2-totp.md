# AI CLI Gateway — Phase 2 (TOTP authenticator login)

Status: APPROVED
Owner: claude-opus
Created: 2026-06-13
Module: ai_cli_gateway
Task: T02 Phase 2 — TOTP authenticator login (gateway + RN)
PlanImportance: important

<!--
Plan reading contract: user reads Part 1; agent executes from Part 2 only.
Replaces the Phase 1 static per-user token with a TOTP login that mints a session token.
-->

## Phần 1 - Tiếng Việt cho user (agent không dùng để code)

### Tóm tắt yêu cầu
- Hiện tại / vấn đề: Phase 1 dùng token tĩnh bake sẵn trong app. Bạn muốn đăng nhập bằng **mã 6 số từ app authenticator** (Google/Microsoft Authenticator), nhập lại mỗi lần dùng.
- Sau sửa / mục tiêu: Thêm đăng nhập TOTP. Admin (bạn) enroll từng user trên server → quét QR vào Authenticator 1 lần. App: nhập user + mã 6 số → gateway verify → cấp **session token** tạm → vào chat. Mở lại app phải nhập mã lại.
- Mặc định hoặc ví dụ cụ thể: TOTP chuẩn RFC 6238 (30s/bước, 6 số, SHA1 — đúng Google Authenticator). Secret + session lưu **file ngoài repo** `~/.ai-cli-gateway/` (chmod 600). Session TTL mặc định 12 giờ (env `AI_CLI_SESSION_TTL`), nhưng app giữ token in-memory nên đóng app là phải nhập lại.
- Kết quả user thấy: Mở app → màn **Đăng nhập** (user + ô 6 số) → nhập mã từ Authenticator → vào thẳng chat. Mã sai → báo lỗi; thử sai nhiều lần → khoá tạm.

### Phạm vi làm
- Sẽ sửa backend: thêm `src/ai_cli_gateway/auth_totp.py` (TOTP RFC6238 + enroll CLI), `auth_store.py` (lưu secret + session ngoài repo); thêm endpoint `POST /api/v2/ai-cli/auth/login`; sửa `security.py` để /chat yêu cầu **session token** thay token tĩnh; thêm chống brute-force login.
- Sẽ sửa frontend/UI: thêm `React Native/src/screens/LoginScreen.tsx`, `hooks/useAuth.ts` (token in-memory); sửa `App.tsx` (chưa đăng nhập → LoginScreen), `aiCliClient.ts`/`useCliChat.ts` dùng session token.
- Sẽ sửa test/docs: `tests/test_auth_totp.py` (test-vector RFC6238), `tests/test_auth_store.py`, mở rộng `test_routes_integration.py` (login + /chat cần session); EXPLANATION.md; module_tasks.
- Nguồn dữ liệu / API / bảng sẽ dùng: file `~/.ai-cli-gateway/totp.json` (user→secret base32, chmod 600) + `sessions.json` (token→user+hạn). Không DB. SMTP/email không dùng (đây là TOTP, không gửi mã).
- Kết quả cuối cùng / dữ liệu đầu ra: `/auth/login` trả JSON `{"token": "...", "expires_in": 43200, "user": "..."}`; `/chat` trả 401 nếu không có session token hợp lệ.
- Không làm: enroll trong app (admin enroll qua CLI trên server); SMS/email OTP; đổi DB bravo.
- File/chức năng nhạy cảm cần tránh: KHÔNG đụng `bravo/` (email-OTP/customer-api), DB bravo, nginx (Phase deploy riêng), `permission_manager`/`@LOCKED`.

### Ngoài phạm vi và dấu hiệu sai cần chặn
- Sai phạm vi nếu: lưu secret TOTP trong repo (lộ qua Read/Grep của agent) hoặc trong DB bravo; hoặc bỏ token tĩnh mà không thay bằng session-token gating; hoặc tự enroll trong app.
- Sai logic nếu: verify TOTP không theo RFC6238 (lệch Google Authenticator); không có cửa sổ ±1 bước cho lệch giờ; không chống brute-force (6 số dễ dò); log secret/mã/token.
- Cần đổi scope trước khi code nếu user muốn: TTL khác; enroll self-service trên app; nhiều thiết bị; backup codes.

### Rủi ro và bảo mật
- Rủi ro chính: TOTP 6 số có thể bị dò (1e6 tổ hợp). Mitigate: **rate-limit + lockout** login theo user (vd 5 lần sai/5 phút → khoá tạm); cửa sổ verify hẹp (±1 bước); session token ngẫu nhiên `secrets.token_urlsafe`, lưu server-side, TTL, validate mỗi request.
- Quyền / dữ liệu / bảo mật: secret + session lưu file **ngoài repo** chmod 600; KHÔNG log secret/mã/token; production phải qua HTTPS (nginx Phase sau) để token không lộ trên đường truyền.
- Cần anh duyệt: TTL session 12h ok? lockout 5 lần/5 phút ok? Danh sách user cần enroll (vd `itcaohung`)?

### Cách kiểm chứng
- Test chính: `pytest` — TOTP khớp **test-vector RFC 6238** (bằng chứng đúng thuật toán, không cần lib ngoài); login mã đúng → token, mã sai → 401, quá số lần → 429/khoá; session validate + hết hạn; `/chat` không token → 401, có session token → 200 (fake stub).
- Kết quả mong muốn phải được test chứng minh: assert mã sinh ra tại timestamp cố định khớp vector chuẩn; assert `/chat` từ chối khi thiếu/expired token và chấp nhận khi có token từ `/auth/login`.
- DEV/PROD: test local (venv311) bằng unittest; trên server sau khi deploy chạy enroll thật + login thật.
- E2E hoặc lý do không cần E2E: RN native → Detox/Maestro trên thiết bị; luồng login+chat phủ bằng unit/integration test gateway (chạy được trên Windows).

## Part 2 - English Agent Execution Spec (agent reads this section only)

### User Request / Goal
- User request: Login with a 6-digit code from an authenticator app (Google/Microsoft Authenticator), entered each time; reuse server-side infra; admin enrolls users; store secrets in a file outside the repo.
- Goal: Add a TOTP (RFC 6238) login that mints a short-lived session token; gate /chat on that session token; provide an admin enroll CLI that prints an otpauth QR; RN gets a login screen holding the token in memory.
- Success signal: enroll prints an otpauth URI; `/auth/login` with the current authenticator code returns a token; a wrong code returns 401; brute-force is rate-limited; `/chat` returns 401 without a valid session token and streams with one.

### Scope / Non-goals
- In scope: `auth_totp.py` (RFC6238 + enroll CLI), `auth_store.py` (file store outside repo), `/auth/login` endpoint, session-token gating in `security.py`, login rate-limit/lockout, RN LoginScreen + in-memory auth, tests with RFC6238 vectors.
- Out of scope: in-app self-enroll, SMS/email OTP, multi-device, backup codes, bravo DB changes, nginx (separate deploy phase), the Phase 1 fake-stub behavior (unchanged).
- Modules/files that must not be touched: `bravo/**`, bravo Postgres/Redis, nginx configs, `permission_manager.py`, any `@LOCKED` block.

### Existing Module Contract
- Parent page / route / process: same standalone gateway service (port 9030) from Phase 1; adds an `/auth/login` route and changes the bearer-token meaning from a static map to a minted session token.
- Existing shared component/helper/query/API: reuse Phase 1 `security.GatewayError`, `sanitize_id`, `RateLimiter`; reuse the SSE chat route unchanged except its auth dependency now validates a session token.
- Existing table/filter/export/pagination/permission pattern: none (no DB/table); `select_table_data_patterns` N/A — login is a form + a code, not a data-bound table.
- Must reuse: `security.GatewayError`/`sanitize_id`/`RateLimiter`; the stdlib-only, dependency-light approach from Phase 1; the file-outside-repo principle established for the token store.
- Must not reimplement: the chat/SSE pipeline, the per-user CLI identity (unchanged); session user still flows into `cli_runner` as before.
- Exception allowed only when: TOTP is implemented with stdlib `hmac` per RFC 6238 (canonical algorithm, not bespoke crypto) to keep tests dependency-free and verifiable against published vectors.

### Current Code Reading
- Files read: `src/ai_cli_gateway/security.py` (`resolve_user_from_token` static map, `RateLimiter`, `GatewayError`), `src/ai_cli_gateway/routes.py` (chat depends on `resolve_user_from_token`), `bravo/src/api/otp_email.py` (existing EMAIL-OTP — different mechanism, kept untouched), server facts (claude v2.1.81 authed; codex 0.47).
- Relevant function/class/component/block: `security.resolve_user_from_token` (to switch from static map to session validation); `routes.chat` (auth dependency); RN `aiCliClient`/`useCliChat` (token source) + `App.tsx` (gating).
- Current behavior: chat accepts any bearer present in `AI_CLI_GATEWAY_TOKENS`; no login; token baked into the app at build time.
- Gap vs request: no TOTP, no login, no session token, no brute-force protection.

### Implementation Files
- [NEW] `src/ai_cli_gateway/auth_totp.py` - RFC6238 TOTP (`hmac`/`base64`/`struct`/`time`), `random_base32`, `totp(secret, ts)`, `verify(secret, code, ts, window)`, `build_otpauth_uri`, and an enroll `main()` CLI that prints the otpauth URI (+ ASCII QR if `qrcode` is importable, else URI only). ≤180 lines.
- [NEW] `src/ai_cli_gateway/auth_store.py` - file store under `AI_CLI_AUTH_DIR` (default `~/.ai-cli-gateway`): `totp.json` (user→secret, chmod 600), `sessions.json` (token→{user, expires_at}); `set_secret/get_secret`, `create_session/validate_session/purge_expired`, `record_login_attempt/is_locked`. ≤180 lines.
- [MODIFY] `src/ai_cli_gateway/security.py` - `resolve_user_from_token` now validates a session token via `auth_store.validate_session` (401 if missing/expired); add `LoginLimiter` (per-user attempt window/lockout) reusing the `RateLimiter` shape.
- [MODIFY] `src/ai_cli_gateway/routes.py` - add `POST /api/v2/ai-cli/auth/login` (sanitize user, lockout check, TOTP verify, mint session, return token+expiry); chat route unchanged (its bearer is now a session token).
- [MODIFY] `src/ai_cli_gateway/app.py` - include the login route (same router) and a startup assert that `AI_CLI_AUTH_DIR` resolves outside the repo realpath.
- [NEW] `src/ai_cli_gateway/tests/test_auth_totp.py` - assert `totp()` matches RFC 6238 published vectors; verify window behavior.
- [NEW] `src/ai_cli_gateway/tests/test_auth_store.py` - secret set/get; session create/validate/expire; lockout after N failures.
- [MODIFY] `src/ai_cli_gateway/tests/test_routes_integration.py` - add: login good code → token; bad code → 401; `/chat` without token → 401, with minted session → 200 (fake stub).
- [NEW] `React Native/src/hooks/useAuth.ts` - in-memory `{token,user}` + `login(user,code)` calling `/auth/login`, `logout`.
- [NEW] `React Native/src/screens/LoginScreen.tsx` - user field + 6-digit code field + submit + error.
- [MODIFY] `React Native/App.tsx` - if no token → LoginScreen; else the Web/Chat tabs.
- [MODIFY] `React Native/src/hooks/useCliChat.ts` and `src/api/aiCliClient.ts` - take the session token from `useAuth` instead of the baked `EXPO_PUBLIC_AI_CLI_TOKEN`.

### Code Touch Map
- `src/ai_cli_gateway/auth_totp.py`
  - Block: `totp(secret_b32, for_time)`, `verify(secret_b32, code, for_time, window=1)`, `random_base32(length=32)`, `build_otpauth_uri(user, secret, issuer)`, `main()` enroll.
  - Action: implement RFC6238 (HMAC-SHA1, 30s step, 6 digits, dynamic truncation, big-endian 8-byte counter, 0x7FFFFFFF mask). `verify(secret, code, for_time, window=1) -> matched_step|None` is PURE (no store I/O): reject unless `code` is exactly 6 ASCII digits (before any HMAC), iterate candidate steps [t-1, t, t+1], `hmac.compare_digest` each, and return the matched step (or None). Anti-replay is NOT in `verify` — it is a compare-and-set on `auth_store` performed by the route (see auth_store.accept_step). `random_base32` uses `secrets`-grade entropy. enroll generates+stores secret and prints `otpauth://totp/AICLI:{user}?secret=...&issuer=AICLI&period=30&digits=6`.
  - Reason: standards-correct codes that match Google Authenticator, verifiable by RFC vectors, with timing-safe compare and replay defense.
  - Test: `test_auth_totp.py` RFC6238 vectors (seed `12345678901234567890`) at the published timestamps.
- `src/ai_cli_gateway/auth_store.py`
  - Block: store paths under `AI_CLI_AUTH_DIR`; `set_secret/get_secret`; `create_session(user, ttl)->token`; `validate_session(token)->user|None`; `record_login_attempt/is_locked`.
  - Action: create dir `~/.ai-cli-gateway` `0o700` before first write; JSON files `os.chmod(0o600)` (BOTH totp.json + sessions.json); session token `secrets.token_urlsafe(32)`; `validate_session` checks `now_utc >= expires_at` on EVERY call (it is the expiry authority; `purge_expired` is best-effort GC only); `AI_CLI_SESSION_TTL` parsed with a floor (300s) and ceiling (24h), fail-closed on bad/empty values. `accept_step(user, matched_step) -> bool` does an atomic compare-and-set: accept only if `matched_step > stored last_step`, then store it (RFC6238 §5.2 single-use). Login-attempt records are keyed by client IP AND by (IP, raw-submitted-user) and are recorded even when the user has no secret, so `is_locked` behaves identically for known and unknown users; all attempt/lockout state is file-persisted so it survives a restart (not the in-memory RateLimiter).
  - Reason: secrets/sessions live outside the repo; brute-force resistance.
  - Test: `test_auth_store.py` set/get, expire, lockout.
- `src/ai_cli_gateway/security.py`
  - Block: `resolve_user_from_token`, new `LoginLimiter`.
  - Action: DELETE the static-token path entirely — remove `_load_token_map`, `TOKENS_INLINE_ENV` (`AI_CLI_GATEWAY_TOKENS`), `TOKEN_STORE_ENV`; repurpose `assert_token_store_outside_repo` to guard `AI_CLI_AUTH_DIR`. `resolve_user_from_token` now does an O(1) dict-key lookup via `auth_store.validate_session(token)` (no per-user iteration) and raises the SAME `GatewayError("invalid token", 401)` for missing/expired/invalid; never logs the token. Lockout is authoritative in `auth_store` (file-persisted, survives restart), keyed by BOTH `user` AND client IP; the limiter does not use the in-memory `RateLimiter` (which is per-process).
  - Reason: gate chat on a real login, fully retire the bypassable static token, throttle TOTP guessing across restarts/workers.
  - Test: integration — a valid old `AI_CLI_GATEWAY_TOKENS` value now returns 401 on `/chat`; 401 without/expired token; lockout 429 after repeated bad logins persists across a store reload.
- `src/ai_cli_gateway/routes.py`
  - Block: new `auth_login(request)`.
  - Action: parse {user, code}; require `code` = 6 digits + `sanitize_id(user)`; `is_locked(ip, user)` → 429 (same shape); look up the secret (if none, still compare against a throwaway secret — no early return — to keep timing similar); `matched = auth_totp.verify(secret, code, now)`; accept only if `matched is not None` AND `auth_store.accept_step(user, matched)` returns True (anti-replay); on success `auth_store.create_session` and return `{token, expires_in, user}`; on ANY failure (unknown user / wrong code / replayed step) record the attempt (by ip and ip+user) and return the IDENTICAL `GatewayError("invalid login", 401)`.
  - Reason: the login endpoint; identical work + response shape avoids a user-enumeration oracle.
  - Test: integration good/bad code, lockout.
- `React Native/src/hooks/useAuth.ts`, `screens/LoginScreen.tsx`, `App.tsx`, `hooks/useCliChat.ts`, `api/aiCliClient.ts`
  - Block: auth state + login screen + gating + token wiring.
  - Action: POST /auth/login, hold token in memory, render LoginScreen until authed, pass token to chat client.
  - Reason: deliver the login UX (enter code each app session).
  - Test: `npx tsc --noEmit`; device smoke.

### Proposed Changes
- Gateway gains TOTP login + session tokens; chat auth switches from a static map to session validation. RN gains a login screen and routes the session token into the existing chat client. No change to the SSE/CLI pipeline.

### Proposed Code Delta
- File: `src/ai_cli_gateway/auth_totp.py`
- Existing logic: none (new).
- New logic: RFC6238 TOTP via stdlib hmac-sha1; enroll CLI.
- Why this is the minimal correct change: smallest standards-correct TOTP that needs no third-party package and is verifiable by published vectors.
- Reuse/inheritance compliance: pure stdlib; reuses `auth_store` for persistence; no new crypto invented beyond the RFC algorithm.
- File: `src/ai_cli_gateway/security.py`
- Existing logic: `resolve_user_from_token` reads a static token→user map.
- New logic: validate the bearer as a minted session token; add `LoginLimiter`.
- Why minimal: reuses the existing bearer interface so the chat route is unchanged; only the validation source changes.
- Reuse/inheritance compliance: reuses `GatewayError` + the `RateLimiter` pattern.

### Reuse / Inheritance Review
- Table reuse: N/A (no table; login is a code form).
- Filter reuse: N/A.
- API/helper/query reuse: reuse `GatewayError`, `sanitize_id`, the `RateLimiter` shape, and the SSE chat route.
- Permission/session reuse: session token replaces the static token at the same bearer interface; the per-user CLI identity (CODEX_THREAD_ID/CLAUDE_SESSION_ID) is unchanged.
- Loading/error/empty/export/pagination reuse: RN LoginScreen reuses the app's existing visual style; chat screen unchanged.
- Any exception and reason: implementing TOTP in-repo (stdlib) rather than adding `pyotp` — justified to keep tests dependency-free and verifiable against RFC vectors; algorithm is the published standard, not bespoke crypto.

### Acceptance Criteria
- AC1: `python -m ai_cli_gateway.auth_totp enroll itcaohung` writes a base32 secret to `~/.ai-cli-gateway/totp.json` (chmod 600) and prints an `otpauth://` URI scannable by Google Authenticator.
- AC2: `POST /api/v2/ai-cli/auth/login` with the current code returns `{token, expires_in, user}`; a wrong code returns 401; the token validates on subsequent requests until it expires.
- AC3: `/chat` returns 401 without a valid session token and streams normally with a token minted by `/auth/login` (fake stub).
- AC4: repeated wrong codes for a user trigger a lockout (429) within the configured window; correct code after the window works again.
- AC5: a token from the old `AI_CLI_GATEWAY_TOKENS` env returns 401 on `/chat` (the static-token path is removed, not a fallback).
- AC6: replaying an already-accepted code in the same 30s step is rejected (anti-replay); unknown-user, wrong-code, and locked-account all return an identical response shape (no user-enumeration oracle).

### Security Review
- Auth/session impact: TOTP login mints a server-side session token (random, TTL, validated each request); replaces the static token.
- Permission/role impact: only enrolled users (present in `totp.json`) can obtain a token; the CLI per-user identity is unchanged.
- Input validation / schema: `user` regex from Phase 1; `code` must be 6 digits; JSON body validated.
- SQL injection / query safety: N/A (no SQL).
- XSS / HTML / markdown rendering: login fields are plain inputs; no HTML sink.
- CSRF/CORS: token-based; CORS restricted as in Phase 1.
- Secret/token/log redaction: never log secrets, codes, or tokens; enroll prints the URI to stdout only (not logs).
- Upload/path traversal: no uploads; `AI_CLI_AUTH_DIR` asserted outside the repo realpath at startup.
- Audit/privacy: log {user, event login_ok/login_fail, ts} only — no code/secret/token.
- Security test or concrete N/A reason: RFC6238 vector test; 401 on bad code; lockout test; `/chat` 401 without session.

### Security / Permission Source Review
- Auth/session source evidence: `auth_store.validate_session` (token→user+expiry) called from `security.resolve_user_from_token`; `auth_totp.verify` in `routes.auth_login`.
- Permission/role source evidence: `auth_store.get_secret(user)` gates who can log in; enrollment is admin-only via the CLI (no in-app enroll endpoint).
- User input fields: `user`, `code` validated in `routes.auth_login`/`security`.
- SQL/query construction evidence: none.
- XSS/rendering evidence: `LoginScreen.tsx` uses RN TextInput; no HTML.
- Secrets/logging evidence: `security.redact` used; enroll URI printed to stdout, never logged; secrets file chmod 600 outside repo.
- Upload/path traversal evidence: startup assert `AI_CLI_AUTH_DIR` realpath not under repo realpath.
- Audit/privacy evidence: content-free login audit documented in EXPLANATION.md.
- Blocking security risks: 6-digit brute-force — mitigated by lockout + narrow verify window + HTTPS in prod (nginx phase); documented residual.
- Reviewer conclusion required: yes — important plan needs a read-only CLI reviewer PASS before code.

### Test Plan
- Unit/API tests command: `pytest src/ai_cli_gateway/tests/test_auth_totp.py src/ai_cli_gateway/tests/test_auth_store.py` (tests are unittest-style, so also runnable via `python -m unittest` or per-file `python src/ai_cli_gateway/tests/test_auth_totp.py`).
- Typecheck/build: `python -m py_compile src/ai_cli_gateway/auth_totp.py src/ai_cli_gateway/auth_store.py src/ai_cli_gateway/security.py src/ai_cli_gateway/routes.py`; RN `npx tsc --noEmit`.
- Smoke: enroll a test user, login via curl with a computed code, call `/chat` with the returned token.
- Docs-code drift gate: `python3 scripts/check_docs_code_drift.py --files src/ai_cli_gateway/auth_totp.py src/ai_cli_gateway/auth_store.py src/ai_cli_gateway/security.py src/ai_cli_gateway/routes.py src/ai_cli_gateway/app.py --changed-docs module_tasks/ai_cli_gateway.md docs/plans/2026-06-13-ai-cli-gateway-phase2-totp.md src/ai_cli_gateway/EXPLANATION.md`.
- Regression guard: `python3 scripts/regression_guard.py --files src/ai_cli_gateway/security.py src/ai_cli_gateway/routes.py`.

### E2E Test Plan
- E2E: N/A — React Native native app + API gateway, no browser/web UI, so a Playwright/tests-e2e browser spec is not applicable; E2E coverage is pytest integration (RFC6238 vectors, login/replay/lockout, /chat gating) plus server public verify and on-device login. The earlier web-harness spec is descoped.
- User flow asserted: login form → token → chat stream; wrong code → error shown.
- Source data expected: a fixed test secret + a code computed for a pinned timestamp; the harness asserts the token is returned and the stub streams "Xin chào!".
- Visible evidence planned: `tests/e2e/__screenshots__/ai-cli-auth/`.
- RN native E2E: Detox/Maestro on the user device; the gateway login+gating is covered by unit/integration tests runnable on this box.

### Project Rule Gate
- module_tasks: `module_tasks/ai_cli_gateway.md` T02 IN_PROGRESS (created); files added to `> Files:`.
- enterprise task metadata: `TaskStandard: enterprise-v1`; run `python3 scripts/lint_task_metadata.py --strict --files module_tasks/ai_cli_gateway.md`.
- wiki: none yet; create at close (concrete N/A for build phase).
- skill: `module_service_split` (own service); auth is internal to the gateway.
- EXPLANATION.md: update with the TOTP/session design at code time.
- Durable plan: this file.
- user approval: APPROVED by user on 2026-06-13 (build Phase 2 TOTP; defaults TTL 12h, lockout 5 fails/5 min).
- check_task_ready: `python3 scripts/check_task_ready.py --files src/ai_cli_gateway/auth_totp.py` must be green before code.
- backup: Phase-2 modifies `security.py`, `routes.py`, `app.py`, RN `App.tsx`, `useCliChat.ts`, `aiCliClient.ts` → back them up to `.backups/2026-06-13_ai-cli-gateway-phase2-totp/` before editing.
- File lock: edits via standard tools; locks honored.
- Timezone gate: session expiry stored UTC with explicit offset; timezone_calendar skill already acked.
- Docs-code drift gate: command in Test Plan.
- Regression/deploy gate: DEV verify; server enroll/login after deploy; nginx is a later phase.

### Rollback Plan
- Code rollback: `git revert` the Phase 2 commit, or restore from `.backups/2026-06-13_ai-cli-gateway-phase2-totp/`.
- Data/schema rollback: delete `~/.ai-cli-gateway/` (re-enroll needed).
- Service restart needed: restart the gateway DEV unit after deploy.

### Blast Radius
- Direct modules: `ai_cli_gateway` (auth), `react_native` (login screen + token wiring).
- Shared utils/configs: none outside the gateway; no bravo/nginx/DB change.
- DB/API/public contract: `/chat` now requires a session token; new `/auth/login`; no DB.

### Commit Plan
- Local commit message: split into (1) `feat(ai_cli_gateway): TOTP login + session-token gating + tests`, (2) `feat(react_native): login screen + in-memory auth`, (3) `docs(ai_cli_gateway): Phase 2 EXPLANATION + task + plan`.
- Generated registry auto-commit: post-commit regenerates `module_tasks/_REGISTRY.md` if it changes.
- Push: no, unless the user explicitly asks.

### Plan Review Evidence
- Plan importance: important (authentication/security feature).
- Reviewer: Claude CLI read-only/plan mode, `--model opus`; must PASS before code.
- Important plan review command (run at code gate):
  `printf '%s' "Independent reviewer. Read ONLY: docs/plans/2026-06-13-ai-cli-gateway-phase2-totp.md; module_tasks/ai_cli_gateway.md; .agent/skills/module_service_split/SKILL.md; src/ai_cli_gateway/security.py; src/ai_cli_gateway/routes.py. Do NOT Glob/scan. Judge the TOTP/session design (RFC6238 correctness, secret storage outside repo, brute-force lockout, session validation, no secret/token logging). Return Read Ledger then PASS or numbered blocking findings with file:line." | claude -p --permission-mode plan --model opus --allowedTools Read Grep`
- Read Ledger (recorded at review time): module_tasks/ai_cli_gateway.md; wiki — none yet (N/A); skill module_service_split; source files read — security.py, routes.py; plus the Code Touch Map files.
- Result: round-1 BLOCKING (5) + round-2 BLOCKING (3) addressed; round-3 independent re-review VERDICT PASS — backend implementable now (server HTTPS/deploy gated separately). 7 implementation residuals tracked (atomic read-modify-write/file-lock for accept_step+attempts; identical 401 for missing/expired session; tz-aware UTC epoch clock; bounded per-user last_step; chmod 0600/0700 before write, no-op on win32 so realpath assert is the win guard; startup fail-closed if AI_CLI_AUTH_DIR under repo, home via Path.home(); tests reload store from disk for replay + lockout-persist).
- Round-2 fixes: `verify` is pure and returns the matched step (no store I/O, RFC-vector testable); anti-replay is an atomic compare-and-set `auth_store.accept_step` called by the route (accept only if matched_step > last_step); lockout keyed by IP and (IP, raw-user), recorded even for unknown users, with identical `GatewayError("invalid login",401)` and no early-return shortcut, removing the enumeration oracle.
- Blocking findings (2026-06-13 round-1, now addressed): (1) static-token path must be DELETED not kept as fallback (AC5); (2) session validation O(1) keyed lookup + identical 401 shape + never log token; (3) constant-time code compare + per-step single-use anti-replay (RFC6238 §5.2, AC6); (4) lockout persisted in auth_store keyed by user+IP with identical failure response (no enumeration oracle); (5) `validate_session` checks expiry every call + TTL floor/ceiling fail-closed. Residuals (chmod 0600 files + 0700 dir, 6-ASCII-digit code validation, secrets-grade entropy, no secret/code/token logging) folded into the Code Touch Map and Security Review.

### Test Evidence
- Commands planned: unittest (RFC6238 vectors, store, login/lockout, /chat gating), py_compile, tsc, curl smoke, docs-code drift, regression guard.
- PASS output summary planned: TOTP matches RFC vectors; login good→token / bad→401 / lockout→429; /chat 401 without token; drift OK.
- Docs-code drift evidence planned: mapped auth files + task/plan/EXPLANATION as changed-docs.
- UI/data evidence planned: web-harness login+chat screenshot; RN device smoke from user.
- E2E screenshot/video absolute path planned: `i:/AI NEW/tests/e2e/__screenshots__/ai-cli-auth/`.

### Runtime State / Mutable Notes
- 2026-06-13: Server facts confirmed — claude v2.1.81 installed + authenticated (returned READY); codex 0.47; existing auth on server is EMAIL-OTP (customer-api) which we are NOT reusing (user chose a new TOTP authenticator flow). Design decisions: admin-enroll CLI, secrets+sessions in `~/.ai-cli-gateway/` outside repo, in-memory token in the app (re-enter code each launch). Awaiting user approval of scope + TTL/lockout/user-list; on approval: run the important-plan reviewer, record PASS, flip Status to APPROVED, back up the modified files, then code.
- 2026-06-13 (user approved scope; round-1 review = BLOCKING, addressed): reviewer flagged 5 items (static-token removal, O(1) session validation, anti-replay + constant-time compare, persisted user+IP lockout with identical failure, expiry-on-every-call + TTL bounds). All folded into the Code Touch Map, Acceptance Criteria (AC5/AC6), and Security Review. Files backed up to .backups/2026-06-13_ai-cli-gateway-phase2-totp/. Next: re-run reviewer to PASS, flip Status APPROVED, then code gateway + RN + tests.
