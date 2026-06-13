# ai_cli_gateway
> Wiki: chưa có (tạo wiki khi làm module)
> Skill: module_service_split
> Files: src/ai_cli_gateway/__init__.py, src/ai_cli_gateway/app.py, src/ai_cli_gateway/routes.py, src/ai_cli_gateway/cli_runner.py, src/ai_cli_gateway/session_store.py, src/ai_cli_gateway/models.py, src/ai_cli_gateway/security.py, src/ai_cli_gateway/run_dev.py, src/ai_cli_gateway/EXPLANATION.md, src/ai_cli_gateway/tests/__init__.py, src/ai_cli_gateway/tests/fake_claude_stub.py, src/ai_cli_gateway/tests/test_cli_runner.py, src/ai_cli_gateway/tests/test_session_store.py, src/ai_cli_gateway/tests/test_security.py, src/ai_cli_gateway/tests/test_routes_integration.py, src/ai_cli_gateway/auth_totp.py, src/ai_cli_gateway/auth_store.py, src/ai_cli_gateway/tests/test_auth_totp.py, src/ai_cli_gateway/tests/test_auth_store.py, src/ai_cli_gateway/user_directory.py, src/ai_cli_gateway/tests/test_user_directory.py
> Status: active

> ⛔ MODULE MỚI: trước khi viết code BẮT BUỘC đọc skill `module_service_split` (.agent/skills/module_service_split/SKILL.md) để định nghĩa service boundary + thin aggregator. KHÔNG build standalone monolith. Module này là service tách riêng (port riêng), đã thêm `module_service_split` vào dòng `> Skill:`.

## Prompt-Cache Authoring Rule
- Keep the module header, wiki/skill/files, main flows, and mind map stable; these are the reusable context prefix for both Codex and Claude.
- Put the current `S: IN_PROGRESS` task near the top of `## Tasks`; long DONE/DEPLOYED history is audit context and should be read only when needed.
- Put mutable evidence, validation logs, user verification, artifacts, and limitations late in each task entry so volatile state does not disrupt the stable prefix.

## Main Flows
### F01: Chat lượt → spawn CLI thật trong repo → stream về app
- Summary: App mobile gửi 1 lượt chat (text + ảnh + user + cli + conversation_id); gateway spawn `claude -p`/`codex exec` trong cwd=repo để hooks/MCP/git-hooks Oshima áp dụng, rồi stream token về.
- Trigger: `POST /api/v2/ai-cli/chat` từ React Native (SSE).
- Outcome: App nhận stream `data:{token}` … `data:{done, full_response, session_id}`; mọi side effect (sửa file) bị các gate Oshima kiểm soát theo user.
#### Step 1: Nhận request + xác thực + resolve identity
- What: Validate bearer token + body; map (user, conversation_id) → CLI session id; chuẩn bị env.
- Files: src/ai_cli_gateway/routes.py, src/ai_cli_gateway/security.py, src/ai_cli_gateway/session_store.py
- Substeps:
  - Bắt buộc có `user` (định danh người dùng) trong body/header; thiếu → 400.
  - Set `CLAUDE_SESSION_ID` (Claude) / `CODEX_THREAD_ID` (Codex) = stable id theo (user, conversation) để lock Oshima cô lập theo user.
#### Step 2: Spawn CLI + stream JSONL → SSE
- What: Chạy `claude -p --output-format stream-json --verbose` (resume nếu có) trong cwd=repo; parse JSONL → SSE token.
- Files: src/ai_cli_gateway/cli_runner.py, src/ai_cli_gateway/routes.py
- Substeps:
  - cwd = OSHIMA_REPO_ROOT của server; env workspace root trỏ repo để MCP safe-edit + hooks hoạt động.
  - Lấy `session_id` từ event init/result để lưu cho lượt sau.

## Mind Map
- ai_cli_gateway
  - Service backend `[src/ai_cli_gateway/app.py]`
    - Endpoint `POST /api/v2/ai-cli/chat` `[routes.py]`
      - API: `POST /chat` (SSE)
      - Condition: bearer token hợp lệ + `user` bắt buộc
      - Handler: `cli_runner.run_claude_stream` `[cli_runner.py]`
      - Skill: `module_service_split`
    - Endpoint `GET /health` `[app.py]`
    - Endpoint `POST /api/v2/ai-cli/upload` (Phase 2) `[routes.py]`

## Features
- [ ] Phase 1: Gateway (Claude headless, MCP-safe-edit-only writes; Bash/Edit/Write denied), SSE streaming, multi-turn resume, dual per-user identity, per-user token + rate-limit, DEV verify then nginx public
- [ ] Phase 2: Gửi ảnh → vision; thêm Codex CLI + selector; siết auth/rate-limit
- [ ] Phase 3: Codex write-path qua MCP safe-edit (sandbox read-only) + cutover PROD + nginx hard-route

## Task Entry Template
Copy this block into `## Tasks` for every new active task. New tasks use the enterprise metadata standard so `scripts/lint_task_metadata.py` and `scripts/check_task_ready.py` can gate code readiness consistently.

```markdown
### T01: [IN_PROGRESS] <short title>
- S: IN_PROGRESS | Created: YYYY-MM-DDTHH:MM+07:00 | TaskStandard: enterprise-v1 | Priority: P2 | Type: feature | Size: M | Risk: R1 | AgentMode: assisted | Owner: <agent> | Reviewer: <person-or-N/A>
- BusinessImpact: medium | UserImpact: medium | Environment: dev | AffectedModules: <module slug> | Dependencies: none
- AcceptanceCriteria: AC1 <observable result>; AC2 <observable result>
- SecurityImpact: low | DataImpact: low | Rollback: revert commit or restore backup
- E2ERequired: yes | E2EReason: user-facing flow | Plan: docs/plans/YYYY-MM-DD-<slug>.md | Evidence: pending until validation
- Test: concrete unit/API command or N/A reason; typecheck/build; tests/e2e/test-<module>-<feature>.spec.ts with UI/data assertion
```

Enterprise field guide:
- `Priority`: `P0` outage/security/data-loss, `P1` production/customer-blocking, `P2` normal important work, `P3` docs/spike/cleanup.
- `Type`: `bug`, `feature`, `improvement`, `automation`, `refactor`, `docs`, `infra`, `support`, `spike`, `process`.
- `Risk`: `R0` docs-only, `R1` narrow behavior, `R2` API/data/workflow, `R3` money/permission/prod/data-loss.
- `SecurityImpact` / `DataImpact`: `none`, `low`, `medium`, `high`, `critical`.
- `E2ERequired`: `yes`, `no`, or `conditional`; `no` needs a concrete `E2EReason`.

## Tasks

### T01: [IN_PROGRESS] Phase 1 — AI CLI gateway service (Claude headless, SSE, multi-user)
- S: IN_PROGRESS | Created: 2026-06-13T10:00+07:00 | TaskStandard: enterprise-v1 | Priority: P2 | Type: feature | Size: L | Risk: R3 | AgentMode: assisted | Owner: claude-opus | Reviewer: khoacaohung
- BusinessImpact: medium | UserImpact: high | Environment: dev | AffectedModules: ai_cli_gateway, react_native | Dependencies: Claude CLI installed+authed on 124.158.10.34; repo present on server; FastAPI runtime; MCP bravo-safe-edit loadable by claude -p; nginx for public route
- AcceptanceCriteria: AC1 `POST /api/v2/ai-cli/chat` trả SSE khung `data: ` (token rồi `done` kèm `session_id`), lượt 2 cùng conversation truyền `--resume`+session_id lượt 1; AC2 spawn argv set CẢ `CODEX_THREAD_ID` lẫn `CLAUDE_SESSION_ID` = cùng giá trị per-user, owner B bị `FILE_LOCKED` khi A giữ lock; AC3 argv cấm Bash/Edit/Write và chỉ cho Read/Grep/Glob+`mcp__bravo-safe-edit__*`, server-smoke chứng minh ghi built-in bị từ chối còn ghi qua MCP tới path chưa-ready bị TASK_READY chặn; AC4 thiếu user→400, token sai→401, codex→501, message>32KB→413, quá rate-limit→429; AC5 sau DEV verify, nginx hard-route phục vụ public + `check_nginx_domain_parity.sh` OK
- SecurityImpact: high | DataImpact: medium | Rollback: revert commit hoặc restore .backups; dừng systemd unit DEV của gateway
- E2ERequired: conditional | E2EReason: màn hình RN là native → E2E mobile dùng Detox/Maestro chứ không Playwright; phần SSE gateway phủ bằng integration test (pytest httpx) + 1 trang web-harness Playwright tối thiểu assert stream token | Plan: docs/plans/2026-06-13-ai-cli-gateway-phase1.md | Evidence: backend gateway built + 42 unittests PASS (local, fake CLI stub: argv allow/deny, dual identity, resume, SSE data: framing, token/rate/validation, real subprocess stream) + py_compile + docs-code drift OK on 2026-06-13; RN screen + Phase-0 server spike + public still pending
- Test: pytest src/ai_cli_gateway/tests/ (parse JSONL→token; owner-id resolver; argv allow/deny + dual identity env; sanitize; rate-limit 429) ; py_compile module; integration /chat với fake-CLI stub assert khung `data: ` + done; Playwright web-harness assert token "Xin chào!" + done; check_nginx_domain_parity.sh khi thêm route

### T02: [IN_PROGRESS] Phase 2 — TOTP authenticator login (gateway + RN)
- S: IN_PROGRESS | Created: 2026-06-13T15:00+07:00 | TaskStandard: enterprise-v1 | Priority: P2 | Type: feature | Size: M | Risk: R3 | AgentMode: assisted | Owner: claude-opus | Reviewer: khoacaohung
- BusinessImpact: medium | UserImpact: high | Environment: dev | AffectedModules: ai_cli_gateway, react_native | Dependencies: gateway Phase 1; admin enroll on server
- AcceptanceCriteria: AC1 lệnh admin enroll tạo secret + otpauth QR cho user, lưu file ngoài repo chmod 600; AC2 `POST /api/v2/ai-cli/auth/login` {user,code} verify TOTP RFC6238 → cấp session token TTL, code sai → 401; AC3 /chat yêu cầu session token hợp lệ (token tĩnh cũ bị loại bỏ); AC4 RN LoginScreen nhập user+code → token in-memory → vào chat; mở lại app phải nhập code lại
- SecurityImpact: high | DataImpact: low | Rollback: revert commit; xóa store ~/.ai-cli-gateway
- E2ERequired: conditional | E2EReason: RN native dùng Detox/Maestro trên thiết bị; TOTP verify + login + chat-gating phủ bằng unit test (RFC6238 vectors) + integration test gateway | Plan: docs/plans/2026-06-13-ai-cli-gateway-phase2-totp.md | Evidence: backend done — 54 unit/integration tests PASS on 2026-06-13 (RFC6238 vectors; anti-replay accept_step; lockout persist; session create/validate/expire+TTL bounds; login good→token / bad/unknown→identical 401 / replay→401; old static token→401; /chat gated on session) + py_compile OK; RN login UI + server deploy still pending
- Test: pytest src/ai_cli_gateway/tests/ (TOTP RFC6238 vectors; login verify + 401; session create/validate/expire; /chat requires session) ; py_compile ; RN npx tsc --noEmit
```

