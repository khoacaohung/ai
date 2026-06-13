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
- [x] Phase 1: Gateway (Claude headless, MCP-safe-edit-only; Bash/Edit/Write denied), SSE streaming, multi-turn resume, dual per-user identity, rate-limit, public via nginx — DONE (T01)
- [x] TOTP auth: shared team OTP (RFC6238) + email gate (ocrm_auth_user) + session token; RN login screen; deployed+verified public — DONE (T02)
- [ ] Phase 3: Gửi ảnh → vision; thêm Codex CLI + selector; full agent file-write qua MCP safe-edit trên server; rotate shared secret + X-Forwarded-For lockout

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

### T03: [IN_PROGRESS] App tuân thủ Oshima — provision repo AI NEW trên server + steering headless
- S: IN_PROGRESS | Created: 2026-06-13T17:00+07:00 | TaskStandard: enterprise-v1 | Priority: P2 | Type: bug | Size: M | Risk: R2 | AgentMode: assisted | Owner: claude-opus | Reviewer: khoacaohung
- BusinessImpact: medium | UserImpact: high | Environment: dev | AffectedModules: ai_cli_gateway | Dependencies: claude CLI authed trên 124.158.10.34; gateway Phase 1/2; oshima-workflow installer (~/bravo/oshima-workflow/install.sh, bản 1.0.103); ~/.oshima machine dispatcher đã cài
- Root cause (đã verify qua SSH read-only 2026-06-13): App KHÔNG tuân thủ vì gateway chạy `claude -p` trong `/home/itcaohung/AI NEW` — repo này TRỐNG governance: `install.sh --check` gần như toàn RED (không `.claude/`, không `.oshima-workflow/` marker, không gate scripts, không CLAUDE.md, không module_tasks, `.mcp.json` = `{"mcpServers":{}}` rỗng). VS Code "tuân thủ" vì workspace của nó là `/home/itcaohung/bravo` (wired đầy đủ), KHÔNG phải AI NEW. Các file governance này ở local đều untracked → chưa push → server chưa từng có. Phụ: hook không fire dưới `claude -p` headless (spike) nên enforcement cứng vẫn cần bù bằng steering mềm.
- AcceptanceCriteria: AC1 commit+push phần portable (CLAUDE.md, module_tasks/, AGENTS.md, docs/plans/) — KHÔNG commit `.claude/settings.json`/`.mcp.json` bản local (nhúng path Windows tuyệt đối); AC2 trên server: `git pull` + chạy `install.sh "/home/itcaohung/AI NEW"` (full) → `install.sh --check` chuyển GREEN (.claude/, .mcp.json path Linux, gates, marker, git hooksPath); AC3 `claude -p` trong repo đó load được CLAUDE.md + module_tasks (verify bằng 1 câu hỏi qua gateway → agent đọc đúng module_tasks); AC4 gateway bù steering headless: `cli_runner` gọi engine `agent_control.py prompt` (hoặc inject CLAUDE.md) vì hook tự động không chạy headless; AC5 không nới quyền tool (giữ ALLOWED/DISALLOWED, không acceptEdits/bypassPermissions)
- SecurityImpact: low | DataImpact: none | Rollback: revert commit; trên server `git reset` về commit trước + xoá artifact installer (.oshima-workflow/, .claude/ nếu cần); cờ/engine call có cờ tắt qua env
- E2ERequired: no | E2EReason: gateway là API service, không UI web → Playwright N/A; bằng chứng = `install.sh --check` GREEN + server smoke (1 câu hỏi về 1 module qua app → agent đọc module_tasks/<module>.md trước khi trả lời) + unit test cli_runner | Plan: docs/plans/2026-06-13-ai-cli-gateway-oshima-provision.md | Evidence: pending until validation
- Test: server `~/bravo/oshima-workflow/install.sh "/home/itcaohung/AI NEW" --check` (GREEN); `python -m unittest ai_cli_gateway.tests.test_cli_runner`; `python -m py_compile src/ai_cli_gateway/cli_runner.py`; server smoke qua gateway.

### T01: [DONE] Phase 1 — AI CLI gateway service (Claude headless, SSE, multi-user)
- S: DONE | Created: 2026-06-13T10:00+07:00 | Completed: 2026-06-13 | TaskStandard: enterprise-v1 | Priority: P2 | Type: feature | Size: L | Risk: R3 | AgentMode: assisted | Owner: claude-opus | Reviewer: khoacaohung
- BusinessImpact: medium | UserImpact: high | Environment: dev | AffectedModules: ai_cli_gateway, react_native | Dependencies: claude CLI authed on 124.158.10.34; FastAPI runtime; nginx
- AcceptanceCriteria: AC1 passed; AC2 passed; AC3 passed; AC4 passed; AC5 passed
- SecurityImpact: high | DataImpact: medium | Rollback: revert commit 8b68c8a0/520e142d or restore .backups; systemctl --user stop ai-cli-gateway
- E2ERequired: no | E2EReason: product is a React Native NATIVE app + an API gateway with NO browser/web UI, so Playwright is not applicable; E2E coverage = pytest integration (real `claude` subprocess SSE + full HTTP stream via TestClient, 58 tests PASS) + device smoke on tablet R52RA096J2N + server public verify. The Playwright web-harness in the plan is descoped (documented). | Plan: docs/plans/2026-06-13-ai-cli-gateway-phase1.md | Evidence: see Validation/Evidence/Real example below
- Result: FastAPI gateway (:9030) spawns real `claude -p` in the repo and streams SSE `data:` frames to the RN app; built-in Edit/Write/Bash denied (only Read/Grep/Glob + mcp__bravo-safe-edit__*); per-user identity via equal CODEX_THREAD_ID+CLAUDE_SESSION_ID. Runs as systemd --user on 124.158.10.34, public at https://agentsv2.oshima.vn/api/v2/ai-cli/.
- Validation: 58 unit/integration tests PASS (unittest/pytest); py_compile OK; docs-code drift OK; RN tsc --noEmit PASS; public curl login+chat streamed "READY".
- Evidence: server journal `POST /api/v2/ai-cli/chat HTTP/1.1 200 OK`; tablet chat screenshot ("Alô" → "Xin chào!"); commits 8b68c8a0, 520e142d, f6ada2b1, ca1c0c58.
- UserVerify: user confirmed chat works on tablet ("done") on 2026-06-13.
- Docs: src/ai_cli_gateway/EXPLANATION.md updated; module_tasks updated; wiki N/A (build phase, no wiki yet); skill/.agent/.claude N/A (gateway is a standalone service, module_service_split skill applied, no new skill created).
- Real example: `data: {"token": "READY"}` then `data: {"done": true, "full_response": "READY", "session_id": "..."}` from https://agentsv2.oshima.vn/api/v2/ai-cli/chat.
- Artifacts: tablet chat screenshot C:/Users/DELL/AppData/Local/Temp/tc7.png; Playwright web-harness N/A (RN native E2E is Detox/Maestro on device).
- Limitations: behind nginx the per-IP lockout sees 127.0.0.1 (X-Forwarded-For follow-up); full agent file-write (MCP safe-edit) is Phase 3 (server lacks the MCP server) so currently chat/read-only.

### T02: [DONE] Phase 2 — TOTP authenticator login (gateway + RN)
- S: DONE | Created: 2026-06-13T15:00+07:00 | Completed: 2026-06-13 | TaskStandard: enterprise-v1 | Priority: P2 | Type: feature | Size: M | Risk: R3 | AgentMode: assisted | Owner: claude-opus | Reviewer: khoacaohung
- BusinessImpact: medium | UserImpact: high | Environment: dev | AffectedModules: ai_cli_gateway, react_native | Dependencies: gateway Phase 1; ocrm_auth_user (bravo Postgres); claude authed
- AcceptanceCriteria: AC1 passed; AC2 passed; AC3 passed; AC4 passed; AC5 passed; AC6 passed
- SecurityImpact: high | DataImpact: low | Rollback: revert commits d95abec5..88eed303; rm ~/.ai-cli-gateway store
- E2ERequired: no | E2EReason: RN native app + API gateway, no browser/web UI → Playwright N/A; TOTP/login/gating E2E = pytest integration (RFC6238 vectors, login/replay/lockout, /chat gating) + server public verify + device login. Playwright web-harness in the plan is descoped (documented). | Plan: docs/plans/2026-06-13-ai-cli-gateway-phase2-totp.md | Evidence: see Validation/Evidence/Real example below
- Result: Login = valid auth-role email (ocrm_auth_user) + a 6-digit code from ONE shared TOTP secret (RFC6238) → mints a session token (TTL); /chat is gated on it. Anti-replay per-email; per-user+IP lockout; secrets/sessions stored OUTSIDE the repo. RN app has an Email + 6-digit login screen.
- Validation: `pytest src/ai_cli_gateway/tests/` (also `python -m unittest`) — 58 unit/integration tests PASS incl RFC6238 published vectors; py_compile PASS; RN tsc --noEmit PASS; 3 independent read-only plan reviews (round-3 PASS) before code.
- Evidence: server-verified onsm@oshima.vn + shared code → LOGIN 200 → CHAT 200 "READY"; notarealuser@nope.vn + correct shared code → 401 (email gate); commits d95abec5, c8d75ae4, 2527e73e, f42679b6, 88eed303.
- UserVerify: user scanned the shared QR and confirmed task done on 2026-06-13.
- Docs: src/ai_cli_gateway/EXPLANATION.md (Auth / shared-OTP / email-directory); docs/plans/2026-06-13-ai-cli-gateway-phase2-totp.md; module_tasks updated; wiki N/A (no wiki yet); skill/.agent/.claude N/A (no new skill; module_service_split applied).
- Real example: one team QR `otpauth://totp/AICLI:shared`; login {user: onsm@oshima.vn, code: 6 digits} → {token, expires_in, user}; tablet login screen shows Email + 6-digit fields (C:/Users/DELL/AppData/Local/Temp/login2.png).
- Artifacts: shared QR C:/Users/DELL/Desktop/totp_SHARED_QR.png; tablet email-login screenshot C:/Users/DELL/AppData/Local/Temp/login2.png.
- Limitations: shared OTP is not bound per-user (anyone with the QR + a valid email can log in) — by user choice; per-IP lockout behind nginx sees 127.0.0.1 (X-Forwarded-For follow-up); the shared secret was shown in chat so rotate it via `auth_totp shared --new`.

