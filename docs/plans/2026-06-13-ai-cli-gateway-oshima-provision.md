# App tuân thủ Oshima — provision repo AI NEW trên server + steering headless

Status: DRAFT
Owner: claude-opus
Created: 2026-06-13
Module: ai_cli_gateway
Task: T03
PlanImportance: normal

## Phần 1 - Tiếng Việt cho user (agent không dùng để code)

### Tóm tắt yêu cầu
- Hiện tại / vấn đề: Cùng 1 câu hỏi, VS Code (mở `/home/itcaohung/bravo`) tuân thủ Oshima — đọc đúng module rồi trả lời; còn App (React Native → gateway → `claude -p` trong `/home/itcaohung/AI NEW`) trả lời chung chung, "không tìm được vấn đề". Đã SSH read-only xác minh: repo `AI NEW` trên server TRỐNG governance — `install.sh --check` gần như toàn RED: không `.claude/` (hooks), không `.oshima-workflow/` marker, không gate scripts, không `CLAUDE.md`, không `module_tasks/`, `.mcp.json` rỗng (`{"mcpServers":{}}`). Vì các file này ở local đều untracked nên chưa bao giờ push lên server. Phụ: hook Claude không fire dưới `claude -p` headless (spike của nhóm) nên enforcement cứng không tự chạy trên đường app.
- Sau sửa / mục tiêu: Repo `AI NEW` trên server được provision đầy đủ như bravo → `claude -p` ở đó load `CLAUDE.md` + `module_tasks/`, central control engage cho phiên interactive, và gateway bù steering cho phiên headless. Kết quả: app đọc đúng module rồi trả lời, giống VS Code.
- Mặc định hoặc ví dụ cụ thể: Provision bằng `~/bravo/oshima-workflow/install.sh "/home/itcaohung/AI NEW"` (idempotent, bản 1.0.103 khớp machine dispatcher đã cài). Đưa nội dung dự án lên bằng **commit + push + pull** phần portable (`CLAUDE.md`, `module_tasks/`, `AGENTS.md`, `docs/plans/`). KHÔNG commit `.claude/settings.json` và `.mcp.json` bản local vì chúng nhúng path Windows tuyệt đối (`I:/AI NEW/...`) — installer tự sinh bản path Linux đúng trên server.
- Kết quả user thấy: Hỏi app 1 câu về 1 module (vd "kiểm tra phần auth của gateway") → agent đọc `module_tasks/ai_cli_gateway.md` trước rồi trả lời bám module; `install.sh --check` trên server chuyển GREEN.

### Phạm vi làm
- Sẽ sửa backend: `src/ai_cli_gateway/cli_runner.py` — bù steering cho headless bằng cách thêm `--append-system-prompt` (hằng `OSHIMA_STEERING`, mang thứ tự đọc CLAUDE.md rồi module_tasks rồi wiki/skill rồi EXPLANATION rồi source) và pin `--model` (env `AI_CLI_CLAUDE_MODEL`, mặc định `opus`). Có cờ env tắt steering (`AI_CLI_OSHIMA_INJECT=0`). Lý do chọn append-system-prompt thay vì gọi engine: engine `agent_control.py prompt` cho agent claude chỉ chạy check-due-reminders (nhắc nhở), không mang steering đọc module.
- Sẽ sửa frontend/UI: Không.
- Sẽ sửa test/docs: `src/ai_cli_gateway/tests/test_cli_runner.py` (test phần inject, fail-open khi engine vắng, allow/deny không đổi); `EXPLANATION.md` (ghi quyết định provision + inject headless); `module_tasks/ai_cli_gateway.md` (đóng task).
- Thao tác vận hành (không phải code repo, làm qua SSH sau khi duyệt): (a) commit+push portable governance, (b) trên server `git pull`, (c) chạy installer full, (d) `--check` GREEN, (e) restart `ai-cli-gateway.service`, (f) smoke.
- Nguồn dữ liệu / API / bảng sẽ dùng: Không DB. Engine `agent_control.py` (do installer cài) là nguồn context inject.
- Kết quả cuối cùng / dữ liệu đầu ra: repo server wired đầy đủ + gateway prepend governance context vào prompt headless.
- Không làm: KHÔNG commit `.claude/settings.json`/`.mcp.json` bản local (path Windows); KHÔNG làm gửi ảnh (Phase 3 riêng); KHÔNG nới quyền tool; KHÔNG bật `--dangerously-skip-permissions`.
- File/chức năng nhạy cảm cần tránh: `auth_*.py`, `security.py`, `routes.py`, danh sách ALLOWED/DISALLOWED tools (giữ NGUYÊN); secret store `~/.ai-cli-gateway/`.

### Ngoài phạm vi và dấu hiệu sai cần chặn
- Sai phạm vi nếu: commit file cấu hình nhúng path tuyệt đối Windows lên git (sẽ hỏng trên Linux); hoặc provision nhầm repo bravo thay vì AI NEW.
- Sai logic nếu: thêm Bash/Edit/Write vào allow list; hoặc đẩy message qua shell (phải giữ exec-list, không shell); hoặc làm lộ token/secret vào prompt inject; hoặc gọi engine làm chậm/treo stream (phải có timeout + fail-open).
- Cần đổi scope trước khi code nếu user muốn: muốn enforcement cứng (block thật) trên app — phải thêm gate ở tầng MCP/route, ngoài plan này.

### Rủi ro và bảo mật
- Rủi ro chính: (1) provision/installer ghi file vào repo server — mitigate: installer idempotent + có `--check`, backup `.oshima-workflow-backup/`; (2) gọi engine có thể chậm/lỗi — mitigate: timeout + fail-open (không có engine/lỗi → bỏ qua inject, vẫn chạy như cũ); (3) commit nhầm config path tuyệt đối — mitigate: chỉ commit danh sách portable đã liệt kê.
- Quyền / dữ liệu / bảo mật: Không nới quyền tool. Engine call chạy read-only để lấy context. Không log prompt/output. Không chạm token store.
- Cần anh duyệt: (1) đồng ý commit+push 4 nhóm file portable (CLAUDE.md, module_tasks/, AGENTS.md, docs/plans/); (2) đồng ý chạy installer full trên server AI NEW + restart service; (3) đồng ý gateway prepend governance context vào prompt headless.

### Cách kiểm chứng
- Test chính: server `~/bravo/oshima-workflow/install.sh "/home/itcaohung/AI NEW" --check` → GREEN các gate chính; `python -m unittest ai_cli_gateway.tests.test_cli_runner`; `python -m py_compile`.
- Kết quả mong muốn phải được test chứng minh: `--check` GREEN; unit test chứng minh argv có `--append-system-prompt` + steering nhắc module_tasks, có `--model opus`, tắt được qua env, allow/deny không đổi; smoke: 1 câu hỏi qua gateway thì agent đọc đúng file trong module_tasks trước khi trả lời (quan sát journal/transcript).
- DEV/PROD: DEV trên 124.158.10.34 (systemd --user). Không có PROD riêng cho module này.
- E2E hoặc lý do không cần E2E: Playwright N/A (API service, không UI web). Bằng chứng = `--check` GREEN + server smoke + unit test.

## Part 2 - English Agent Execution Spec (agent reads this section only)

### User Request / Goal
- User request: Make the React Native app path comply with Oshima the way VS Code does — read the right file under module_tasks before answering.
- Goal: Provision the server `AI NEW` repo with full Oshima wiring (it is currently bare), deploy the portable project governance content via git, and make the headless gateway inject the same governance context the central control injects for interactive sessions.
- Success signal: `install.sh --check` on the server AI NEW repo is GREEN for core gates; a chat turn through the gateway shows the agent reading module_tasks before concluding; cli_runner unit tests pass.

### Scope / Non-goals
- In scope: `cli_runner.py` (governance-context injection for headless), its tests, EXPLANATION.md note, module_tasks closure; ops steps over SSH (git pull + installer + restart + smoke); committing portable governance content.
- Out of scope: image sending (Phase 3); auth/routes/security/session_store; NextJS client; re-enabling hooks under headless; provisioning bravo.
- Modules/files that must not be touched: `auth_totp.py`, `auth_store.py`, `user_directory.py`, `security.py`, `routes.py`, ALLOWED_TOOLS/DISALLOWED_TOOLS, token store.
- MUST NOT commit: local `.claude/settings.json`, local `.mcp.json` (absolute Windows paths `I:/AI NEW/...` would break on Linux). Installer regenerates these on the server with correct Linux paths.

### Existing Module Contract
- Parent page / route / process: `POST /api/v2/ai-cli/chat` → `cli_runner.run_claude_stream` → `claude -p` subprocess (cwd = `/home/itcaohung/AI NEW` per `start-ai-cli-gateway.sh`).
- Central control: `~/.claude/settings.json` global hooks call `~/.oshima/clients/oshima-dispatch.sh` per phase, which routes to `scripts/agent_control.py` inside the repo. Dispatch fail-opens if no `.oshima-workflow/` marker or no engine; dedups when `CLAUDE_PROJECT_DIR` equals the repo (delegates to project hooks). Project hooks do NOT fire under `claude -p` (team spike) so headless gets no governance.
- Existing patterns/helpers: `build_claude_argv`, `build_env`, `run_claude_stream`, `claude_command()`, `FORBIDDEN_FLAGS` guard, env-override pattern (`AI_CLI_*`).
- Must reuse: `build_claude_argv` (extend it), `claude_command()`, the `FORBIDDEN_FLAGS` guard, and the env-override convention.
- Must not reimplement: spawn/stream loop, allow/deny lists, env builder, the governance engine itself.

### Current Code Reading
- Files read: `cli_runner.py`, `routes.py`, `models.py`, `EXPLANATION.md`, `run_dev.py`, `tests/test_cli_runner.py`, local `.claude/settings.json` + hooks, `module_tasks/ai_cli_gateway.md`.
- Server reads (SSH, read-only): `~/.claude/settings.json` (global hooks → oshima-dispatch), `~/.oshima/clients/oshima-dispatch.sh` (routing/dedup/fail-open), `start-ai-cli-gateway.sh` (cwd + OSHIMA_REPO_ROOT correct), `install.sh` (modes + provisions), `install.sh --check` on AI NEW (nearly all RED), `~/.claude/ide/*.lock` (VS Code workspace = bravo / $HOME, not AI NEW), `~/.claude/projects/` (AI NEW session dir exists from past runs).
- Current behavior: gateway runs context-less `claude -p` in a bare repo → generic answers.
- Gap vs request: server repo lacks CLAUDE.md/module_tasks/.claude/.oshima-workflow/real .mcp.json; gateway injects no governance for headless.

### Implementation Files
- [MODIFY] `src/ai_cli_gateway/cli_runner.py` — add `--append-system-prompt OSHIMA_STEERING` and `--model claude_model()` to the spawned argv. `OSHIMA_STEERING` is a constant carrying the Oshima reading order; `claude_model()` reads env `AI_CLI_CLAUDE_MODEL` (default opus). Steering gated by env `AI_CLI_OSHIMA_INJECT` (default on). The forbidden-flags guard still inspects the full argv.
- [MODIFY] `src/ai_cli_gateway/tests/test_cli_runner.py` — test: inject prepends when engine stub present; fail-open (message unchanged) when engine absent or errors; `AI_CLI_OSHIMA_INJECT=0` disables; allow/deny + forbidden-flag invariants unchanged.
- [MODIFY] `src/ai_cli_gateway/EXPLANATION.md` — document the bare-server root cause, provisioning decision, and headless inject.
- [MODIFY] `module_tasks/ai_cli_gateway.md` — close T03 with evidence.
- [GIT-COMMIT, portable content only] `CLAUDE.md`, `module_tasks/**`, `AGENTS.md`, `docs/plans/**`.

### Code Touch Map
- `src/ai_cli_gateway/cli_runner.py`
  - Block: new module constants near `BASE_FLAGS`.
  - Action: add `MODEL_ENV`, `DEFAULT_MODEL = "opus"`, `OSHIMA_INJECT_ENV`, and the `OSHIMA_STEERING` constant (the Oshima reading order).
  - Reason: configurable model + reusable steering text.
  - Test: `test_model_pinned_default_opus`, `test_oshima_steering_appended_by_default`.
  - Block: `claude_model()` + `oshima_inject_enabled()` helpers, then `build_claude_argv`.
  - Action: after `BASE_FLAGS`, append `--model claude_model()`, and when steering enabled append `--append-system-prompt OSHIMA_STEERING`; keep the `FORBIDDEN_FLAGS` guard inspecting the full argv.
  - Reason: inject steering + model on every spawn without touching the stream loop.
  - Test: `test_model_env_override`, `test_oshima_steering_disabled_by_env`, plus existing allow/deny + forbidden-flag tests must still pass.

### Proposed Changes
- File `src/ai_cli_gateway/cli_runner.py`, function `build_claude_argv`: old behavior built argv from command + BASE_FLAGS + allow/deny + session flags, with no model and no system prompt. New behavior additionally appends the `--model` flag with the value from `claude_model()` and (unless `AI_CLI_OSHIMA_INJECT` is off) the `--append-system-prompt` flag carrying the `OSHIMA_STEERING` constant. Reason: the headless run had no model pin (default could differ from the IDE Opus) and no governance steering, so it ignored the workflow. The change is additive and does not alter tool gating; the `FORBIDDEN_FLAGS` guard still rejects bypassing permission modes over the full argv.
- File `src/ai_cli_gateway/tests/test_cli_runner.py`: add tests asserting the two new flags, the steering content mentions module_tasks, the env override/disable paths, and that disabling steering never widens tool permissions.

### Proposed Code Delta
- File: `src/ai_cli_gateway/cli_runner.py`
- Existing logic: `proc.stdin.write(message.encode())`.
- New logic: build `payload = context + message` where `context` comes from the engine `prompt` phase (or fallback), guarded by env + timeout + fail-open; write `payload`.
- Why minimal correct: reuses the existing spawn/stream loop; injection is additive and fail-open, so a missing/broken engine degrades to today's behavior; no tool-gating or auth change.
- Reuse/inheritance compliance: reuses env-override convention and the central engine instead of inventing a parallel steering string.

### Reuse / Inheritance Review
- Table/filter/export reuse: N/A (no UI/DB).
- API/helper/query reuse: reuse `run_claude_stream`, `build_env`, env-override pattern; reuse the central `agent_control.py` engine as the context source.
- Permission/session reuse: ALLOWED/DISALLOWED + session/resume untouched.
- Any exception and reason: none.

### Acceptance Criteria
- AC1: Portable governance content (`CLAUDE.md`, `module_tasks/`, `AGENTS.md`, `docs/plans/`) committed + pushed; local `.claude/settings.json` and `.mcp.json` NOT committed.
- AC2: On server, after `git pull` + `install.sh "/home/itcaohung/AI NEW"`, `install.sh --check` is GREEN for core gates (.claude/settings.json, gate scripts, timezone policy, .mcp.json AI_GOV_WORKSPACE_ROOT, MCP safe-edit, module registry, module-read probe, git hooksPath).
- AC3: A gateway chat turn shows the agent reading the relevant module_tasks file before concluding (server journal/transcript).
- AC4: `cli_runner` injects engine context (prepend) when present, fail-opens when absent, and is disabled by `AI_CLI_OSHIMA_INJECT=0`; allow/deny lists + forbidden-flag guard unchanged (unit-tested).

### Security Review
- Auth/session impact: none (auth code untouched).
- Permission/role impact: none — tool allow/deny unchanged; forbidden-flag guard intact.
- Input validation / schema: engine output is prepended as prompt text only; capped/length-bounded; no eval.
- SQL/XSS/CSRF/CORS: N/A.
- Secret/token/log redaction: no prompt/output logging added; engine run inherits gateway env but its stdout is prompt context (governance text), not secrets; verify engine does not echo env secrets (it emits workflow steering). Add a length cap + strip on the injected context.
- Upload/path traversal: no user-controlled path; steering is a static constant and model is an env string (no filesystem path from user input).
- Subprocess safety: exec-list (no shell), short timeout, fail-open.
- Security test or N/A: `test_no_forbidden_permission_flags` + allow/deny assertions guard privilege; inject fail-open test guards availability.

### Security / Permission Source Review
- Auth/session source evidence: `routes.py`/`security.py` not modified.
- Permission/role source evidence: ALLOWED_TOOLS/DISALLOWED_TOOLS unchanged; asserted by tests.
- User input fields: none added (message already validated/capped in models.py).
- SQL/query construction evidence: N/A — no database access or query construction in this change.
- XSS/rendering evidence: N/A — gateway returns SSE tokens; no HTML/markdown rendering added here.
- Secrets/logging evidence: no new logging; steering is a static constant carrying no secrets.
- Subprocess/path evidence: engine path from realpath repo root; exec-list; timeout.
- Blocking security risks: none identified (pending engine-output review on first run).
- Reviewer conclusion required: normal plan — deterministic gates only.

### Test Plan
- Unit/API tests command: `python -m pytest src/ai_cli_gateway/tests` (pytest runs the unittest suite); also `python -m py_compile src/ai_cli_gateway/cli_runner.py`.
- Typecheck/build: `python -m py_compile src/ai_cli_gateway/cli_runner.py src/ai_cli_gateway/tests/test_cli_runner.py`.
- Server provision check: `~/bravo/oshima-workflow/install.sh "/home/itcaohung/AI NEW" --check` GREEN.
- Smoke: one app/gateway question about a known module → confirm module_tasks read before answer.
- Docs-code drift gate: `python3 scripts/check_docs_code_drift.py --files src/ai_cli_gateway/cli_runner.py --changed-docs src/ai_cli_gateway/EXPLANATION.md module_tasks/ai_cli_gateway.md`.
- Regression guard: existing 58 gateway tests still PASS.

### E2E Test Plan
- Playwright path: N/A — API service + native app, no browser/web UI.
- Visible evidence planned: server journal `POST /api/v2/ai-cli/chat 200` + transcript showing module_tasks read; `install.sh --check` GREEN table.
- If N/A reason: as above.

### Project Rule Gate
- module_tasks: T03 IN_PROGRESS in `module_tasks/ai_cli_gateway.md` (root cause + plan updated).
- enterprise task metadata: `TaskStandard: enterprise-v1` present; run `scripts/lint_task_metadata.py --strict`.
- wiki: none yet (build phase) — N/A.
- skill: `module_service_split` already applied.
- EXPLANATION.md: will add provision + headless-inject note.
- Durable plan: this file.
- user approval: PENDING — awaiting OK on (1) commit list, (2) server installer run + restart, (3) gateway inject.
- check_task_ready: run `python scripts/check_task_ready.py` before code edits.
- File lock: backup + lock `cli_runner.py`, `test_cli_runner.py`, `EXPLANATION.md` to `.backups/2026-06-13_ai-cli-gateway-oshima-provision/` before edit.
- backup: as above; server installer keeps `.oshima-workflow-backup/`.
- Timezone gate: N/A (no time/date code).
- Docs-code drift gate: see Test Plan.
- Regression/deploy gate: rerun gateway tests; `systemctl --user restart ai-cli-gateway` on server after deploy.

### Rollback Plan
- Code rollback: revert this task's commit or restore from `.backups/2026-06-13_ai-cli-gateway-oshima-provision/`.
- Server rollback: restore the timestamped backup `cli_runner.py.bak-*` created before sync; installer artifacts removable via `.oshima-workflow-backup/`; set `AI_CLI_OSHIMA_INJECT=0` to disable steering without redeploy.
- Service restart needed: `systemctl --user restart ai-cli-gateway`.

### Blast Radius
- Direct modules: ai_cli_gateway; server AI NEW repo provisioning.
- Shared utils/configs: new env `AI_CLI_OSHIMA_INJECT` (optional); server `.claude/`, `.mcp.json`, `scripts/` gates generated by installer.
- DB/API/public contract: SSE response shape unchanged; no API contract change.

### Commit Plan
- Local commit 1 (content): `chore(repo): commit portable Oshima governance (CLAUDE.md, module_tasks, AGENTS.md, docs/plans) for server provisioning`.
- Local commit 2 (code): `fix(ai_cli_gateway): inject Oshima governance context into headless claude -p prompt (fail-open)`.
- Generated registry auto-commit: post-commit hook regenerates `module_tasks/_REGISTRY.md` if it changes.
- Push: yes — user approved commit+push for this task. Pull on server is a manual ops step.

### Plan Review Evidence
- Plan importance: normal. CLI reviewer not required; deterministic `check_plan_quality.py` + `check_task_ready.py` apply.
- Result: normal plan uses deterministic gates.
- Blocking findings: none yet.

### Test Evidence
- Commands planned: gateway unittest suite; py_compile; server `install.sh --check`; server smoke.
- PASS output summary planned: tests PASS incl. inject + fail-open; py_compile OK; `--check` GREEN; smoke shows module read.
- Docs-code drift evidence planned: cli_runner.py mapped to EXPLANATION.md + module_tasks.
- UI/data evidence planned: N/A (no UI) — journal + transcript instead.
- E2E screenshot/video path planned: N/A.

### Runtime State / Mutable Notes
- 2026-06-13: Root cause verified via SSH read-only. `install.sh --check` on server AI NEW nearly all RED. `--check` side effect: created `/home/itcaohung/AI NEW/.oshima-workflow/python_cmd` (harmless; part of real install). VS Code compliance traced to bravo workspace, not AI NEW. Awaiting user approval before commit/push, server installer run, and gateway code edit.
