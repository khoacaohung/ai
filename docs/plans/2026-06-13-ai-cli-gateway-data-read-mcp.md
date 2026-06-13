# Read-only data MCP — agent điều tra dữ liệu (giá/tồn/SP) an toàn

Status: APPROVED
Owner: claude-opus
Created: 2026-06-13
Module: ai_cli_gateway
Task: T04
PlanImportance: important

## Phần 1 - Tiếng Việt cho user (agent không dùng để code)

### Tóm tắt yêu cầu
- Hiện tại / vấn đề: Hỏi app "top 10 SP giá lẻ cao nhất", agent tìm đúng skill `oshima-business:stock-price` nhưng skill cần một executor để chạy. Gateway cấm Bash (thiết kế an toàn) nên agent không chạy được, đành in nguyên câu psql kèm một mật khẩu DB (đã redact trong tài liệu) ra cho người dùng — vừa sai (không có dữ liệu thật) vừa lộ mật khẩu. Mật khẩu này đang hard-code trong `app.py` và `api_server.py` trên server nên agent đọc được bằng quyền Read. Gốc rễ: agent chỉ có Read/Grep/Glob, thiếu công cụ ĐỌC DỮ LIỆU an toàn để điều tra đúng/sai.
- Sau sửa / mục tiêu: Cấp cho agent một công cụ đọc dữ liệu read-only thông qua một MCP nhỏ bọc các executor đã có (`mattermost_price_stock_tools.run_price_stock_lookup` và các handler read-only khác trong `mattermost_executor_registry.py`). Các executor này gọi FastAPI nội bộ (`localhost:9002`, ví dụ `/api/v2/pricing/prices-only`, `/api/v2/stock/stock-snapshot`) nên mật khẩu/DB nằm hoàn toàn ở server-side, agent không bao giờ thấy.
- Mặc định hoặc ví dụ cụ thể: Giai đoạn đầu mở 2 capability read-only mà người dùng đang cần: `pricing` và `warehouse` (giá + tồn). Tên tool ví dụ `price_stock_lookup` nhận một câu hỏi tiếng Việt và trả về câu trả lời đã render. Có cờ env bật/tắt MCP.
- Kết quả user thấy: Hỏi "top 10 SP giá lẻ cao nhất" trên app thì agent gọi tool, nhận dữ liệu thật và trả lời; tuyệt đối không in câu query hay mật khẩu.

### Phạm vi làm
- Sẽ sửa backend: thêm một MCP server read-only mới (ví dụ `src/ai_cli_gateway/data_read_mcp.py`) bọc các executor sẵn có; KHÔNG viết lại logic truy vấn. Sửa `src/ai_cli_gateway/cli_runner.py` thêm tool MCP đó vào `ALLOWED_TOOLS`.
- Sẽ sửa frontend/UI: Không.
- Sẽ sửa test/docs: test cho MCP (read-only + không trả credentials); `EXPLANATION.md`; `module_tasks/ai_cli_gateway.md` (đóng task).
- Thao tác vận hành (qua SSH sau khi duyệt): wire MCP vào `.mcp.json` trên server (path Linux, env trỏ FastAPI base), restart gateway, smoke.
- Nguồn dữ liệu / API / bảng sẽ dùng: tái dùng executor registry `mattermost_executor_registry.py` và FastAPI nội bộ `localhost:9002` (pricing/stock). KHÔNG truy vấn DB trực tiếp từ agent.
- Kết quả cuối cùng / dữ liệu đầu ra: agent có tool `price_stock_lookup` (read-only), trả câu trả lời giá/tồn đã render; SSE token về app như cũ.
- Không làm: KHÔNG mở Bash; KHÔNG cho ghi (Edit/Write/mutation); KHÔNG nhúng credentials vào MCP/agent; KHÔNG đụng auth/routes gateway; KHÔNG sửa executor logic.
- File/chức năng nhạy cảm cần tránh: `auth_*.py`, `security.py`, `routes.py`, danh sách DISALLOWED tools. Riêng `app.py`/`api_server.py` (chứa mật khẩu): AGENT KHÔNG sửa (việc của user), NHƯNG việc rotate+gỡ hard-code ở các file này là cổng chặn AC4 — task này không smoke (AC3) được tới khi user xác nhận đã xong. Không phải "việc phụ".

### Ngoài phạm vi và dấu hiệu sai cần chặn
- Sai phạm vi nếu: cho agent chạy psql/Bash trực tiếp; hoặc MCP nhận/đọc credentials rồi trả về agent; hoặc thêm tool ghi dữ liệu.
- Sai logic nếu: MCP tự dựng query SQL mới thay vì gọi executor sẵn có; hoặc trả về chuỗi chứa mật khẩu/connection string; hoặc tool không giới hạn read-only.
- Cần đổi scope trước khi code nếu user muốn: mở thêm nhiều capability (sales_report, customer_debt, order_local...) hoặc cho phép thao tác ghi — phải bàn phạm vi + quyền trước.

### Rủi ro và bảo mật
- Rủi ro chính: (1) lộ thêm credentials — chặn bằng cách MCP chỉ gọi executor/HTTP, không bao giờ trả env/connection string, có test khẳng định; (2) executor có thể nặng/chậm — đặt timeout, fail rõ ràng; (3) phạm vi dữ liệu — chỉ mở capability read-only đã IMPLEMENTED.
- Quyền / dữ liệu / bảo mật: read-only tuyệt đối; agent vẫn cấm Bash/Edit/Write; credentials chỉ ở FastAPI/executor server-side. QUAN TRỌNG: vì Read vẫn được allow, mọi secret còn nằm trong repo thì agent đọc được NGOÀI MCP — nên rotate + gỡ hard-code khỏi app.py/api_server.py (đưa ra env) là **PRECONDITION CHẶN** (AC4), không phải việc phụ "ngoài scope".
- Cần anh duyệt: (1) phạm vi capability mở đầu (pricing + warehouse); (2) đồng ý thêm 1 tool MCP read-only vào ALLOWED_TOOLS (có cờ tắt `AI_CLI_DATA_TOOLS=0`); (3) precondition: rotate mật khẩu + gỡ hard-code khỏi app.py/api_server.py xong (grep không còn plaintext) TRƯỚC khi smoke.

### Cách kiểm chứng
- Test chính: `python -m pytest src/ai_cli_gateway/tests` (thêm test cho MCP: gọi tool trả kết quả read-only; mock executor; assert output không chứa "PGPASSWORD"/connection string); `python -m py_compile` cho file MCP + cli_runner.
- Kết quả mong muốn phải được test chứng minh: tool đăng ký read-only; gọi tool trả nội dung đã render; không có credentials trong output; ALLOWED_TOOLS có tool mới, DISALLOWED vẫn cấm Bash/Edit/Write.
- DEV/PROD: DEV trên 124.158.10.34. Smoke: hỏi "top 10 SP giá lẻ cao nhất" qua gateway thì ra kết quả, journal không thấy query/credentials.
- E2E hoặc lý do không cần E2E: Playwright N/A (API/agent, không UI web). Bằng chứng = unit test MCP + server smoke.

## Part 2 - English Agent Execution Spec (agent reads this section only)

### User Request / Goal
- User request: the app must be able to read/investigate data (prices, stock, top products) to answer correctly, not only read code; and it must never print queries or credentials.
- Goal: give the headless gateway agent a safe read-only data tool by wrapping the existing executors, with all credentials held server-side.
- Success signal: asking for the top 10 retail prices returns real data via a tool call, with no SQL or credentials in the output; tool is read-only; existing tests still pass.

### Scope / Non-goals
- In scope: a new read-only data MCP server wrapping existing executors; wiring it into `cli_runner.py` `ALLOWED_TOOLS`; tests; EXPLANATION.md; task closure; server `.mcp.json` wiring.
- Out of scope: enabling Bash; any write/mutation tool; rewriting query logic; auth/routes changes. The agent will NOT perform the DB password rotation or edit `app.py`/`api_server.py` itself — but this is a sequencing boundary, not a "don't care": AC3 smoke is BLOCKED until the user confirms the rotation + removal of hard-coded secrets (verified by grep). So rotation is user-owned in execution yet a hard gate on this task's smoke.
- Modules/files that must not be touched BY THE AGENT: `auth_totp.py`, `auth_store.py`, `user_directory.py`, `security.py`, `routes.py`, the DISALLOWED_TOOLS set. `app.py`/`api_server.py` (which hold the leaked secret) are also not edited by the agent — but their rotation+secret-removal is the user-owned AC4 gate this task cannot smoke past, not a "don't care."

### Existing Module Contract
- Existing patterns/handlers: `mattermost_executor_registry.py` registers read-only handlers (`mattermost_price_stock_tools.run_price_stock_lookup` for pricing/warehouse; product_list, sales_report, customer_debt, etc.). `run_price_stock_lookup` calls the internal FastAPI base `MATTERMOST_FASTAPI_BASE` (default `localhost:9002`) endpoints `/api/v2/pricing/prices-only` and `/api/v2/stock/stock-snapshot`; credentials live in that FastAPI, not in the caller.
- Existing MCP pattern to mirror: `scripts/codex_safe_edit_mcp.py` (stdio MCP wired in `.mcp.json`, gated/whitelisted by `cli_runner.ALLOWED_TOOLS`).
- Must reuse: the executor handlers and the FastAPI endpoints (no new query/SQL), the existing MCP stdio pattern, and `cli_runner.build_claude_argv` allow-list mechanism.
- Must not reimplement: pricing/stock query logic, DB access, credential handling, or the SSE stream loop.
- Exception allowed only when: never for raw DB/credentials; the MCP is a thin bridge only.

### Current Code Reading
- Files read: `src/ai_cli_gateway/cli_runner.py`, `scripts/codex_safe_edit_mcp.py`, `.mcp.json`; on server `/home/itcaohung/AI Agent/mattermost_executor_registry.py`, `/home/itcaohung/AI Agent/mattermost_price_stock_tools.py`, the `oshima-business:stock-price` SKILL.md, and the chat transcript `~/.claude/projects/-home-itcaohung-AI-NEW/*.jsonl`.
- Relevant handler: `run_price_stock_lookup` (HTTP to FastAPI, returns rendered text); registry `EXECUTOR_REGISTRY` maps modules to handlers with IMPLEMENTED status.
- Current behavior: agent has only Read/Grep/Glob/safe-edit; for a price question it cannot execute, so it printed a psql command with a hard-coded password it Read from `app.py`/`api_server.py`.
- Gap vs request: no read-only data tool exists in the gateway; credentials are reachable via Read and were echoed.

### Implementation Files
- [NEW] `src/ai_cli_gateway/data_read_mcp.py` — stdio MCP server mirroring `codex_safe_edit_mcp.py`. Exposes a HARD-CODED static `TOOLS` allow-list of read-only tool names (initially exactly `["price_stock_lookup"]`) — NOT a dynamic walk of the executor registry — so a future edit cannot silently expose a non-read-only handler. Each tool delegates to the matching read-only executor (`run_price_stock_lookup`) and returns its rendered text. A credential firewall runs on every tool output BEFORE returning: if the output matches the credential pattern set `postgres(ql)?://[^ ]*:[^@ ]+@`, `PGPASSWORD`, `dbname=...password=`, or any DSN with embedded password, the tool FAILS CLOSED (returns an error result, does not stream partial output) rather than redacting-and-continuing. The AI Agent module dir + FastAPI base come from env (`OSHIMA_AI_AGENT_DIR`, `MATTERMOST_FASTAPI_BASE`); the MCP never reads or returns env/credentials.
- [MODIFY] `src/ai_cli_gateway/cli_runner.py` — add the new MCP tool name(s) to `ALLOWED_TOOLS`, gated by `DATA_TOOLS_ENV = "AI_CLI_DATA_TOOLS"` (default on): when off, the tool name is NOT added to the allow-list. DISALLOWED_TOOLS unchanged. Note on `--strict-mcp-config`: that flag (BASE_FLAGS) only controls which MCP *servers* load from `.mcp.json`; it does not grant tool permission. The operative enable/disable is the allow-list — a tool absent from `ALLOWED_TOOLS` cannot be called even if its MCP server is loaded. So the disable path is the cli_runner env flag (unit-testable), independent of server-side `.mcp.json` wiring.
- [NEW/SERVER-OPS] `.mcp.json` on the server gains the `oshima-data-read` stdio entry (Linux path + `OSHIMA_AI_AGENT_DIR`/FastAPI-base env); this is server-side wiring, not a committed local file (local `.mcp.json` embeds Windows paths). Disabling at the allow-list level is sufficient to neutralize the tool without editing `.mcp.json`.
- [NEW] `src/ai_cli_gateway/tests/test_data_read_mcp.py` — unit tests with a mocked executor: `test_price_stock_tool_returns_rendered_text` (happy path); `test_only_readonly_tools_registered` (the static `TOOLS` list equals exactly the read-only allow-list, no extra/write tools); `test_output_fails_closed_on_credential` (ADVERSARIAL: the mocked executor deliberately returns a string containing a fake `postgres://u:secret@h` DSN, and the MCP is asserted to FAIL CLOSED — error result, no secret in output — not just a happy path that never had a secret).
- [MODIFY] `src/ai_cli_gateway/EXPLANATION.md` — document the read-only data MCP and the no-credentials guarantee.
- [MODIFY] `module_tasks/ai_cli_gateway.md` — close T04 with evidence.

### Code Touch Map
- `src/ai_cli_gateway/data_read_mcp.py`
  - Block: static `TOOLS` allow-list + handler dispatch + credential firewall.
  - Action: define `TOOLS` as a hard-coded list of read-only names (initially exactly `price_stock_lookup`); dispatch `price_stock_lookup(query)` to `mattermost_price_stock_tools.run_price_stock_lookup` (module dir via env `OSHIMA_AI_AGENT_DIR`); run the credential pattern set on the result and FAIL CLOSED (error result, no partial) on any match; never expose a tool outside the static list.
  - Reason: thin safe bridge to existing read-only executors with a fail-closed credential firewall and a pinned tool surface.
  - Test: `test_price_stock_tool_returns_rendered_text`, `test_only_readonly_tools_registered`, `test_output_fails_closed_on_credential`.
- `src/ai_cli_gateway/cli_runner.py`
  - Block: `ALLOWED_TOOLS` construction + a `data_tools_enabled()` helper reading `DATA_TOOLS_ENV` (default on).
  - Action: when enabled, append the MCP tool name (for example `mcp__oshima-data__price_stock_lookup`) to the allow-list; when `AI_CLI_DATA_TOOLS=0`, omit it. DISALLOWED_TOOLS unchanged; `FORBIDDEN_FLAGS` guard still inspects full argv.
  - Reason: let the agent call the read-only data tool, with a deterministic, unit-testable disable path that does not depend on editing `.mcp.json`.
  - Test: `test_data_tool_in_allowed_list_by_default`, `test_data_tools_disabled_by_env` (tool absent from argv when off; allow/deny + no-bypass invariants still hold), existing allow/deny + forbidden-flag tests still pass.

### Proposed Changes
- New MCP server `src/ai_cli_gateway/data_read_mcp.py`: registers read-only tools that delegate to the existing executor handlers and return their rendered text. The server resolves the AI Agent module directory and FastAPI base from env so credentials and query logic stay server-side; it refuses to emit anything matching a credential/connection-string pattern. `cli_runner.ALLOWED_TOOLS` gains the new tool name so the gateway agent may call it; DISALLOWED_TOOLS (Bash/Edit/Write/...) is unchanged. Reason: the agent currently cannot read data and leaked a password as a fallback; a thin read-only bridge fixes both the correctness and the leak without weakening the safe-edit governance.

### Proposed Code Delta
- File: `src/ai_cli_gateway/data_read_mcp.py` (new) and `src/ai_cli_gateway/cli_runner.py`.
- Existing logic: gateway exposes only Read/Grep/Glob + safe-edit; no data tool.
- New logic: a read-only MCP tool delegating to existing executors; tool name added to the allow-list.
- Why this is the minimal correct change: reuses existing executors/endpoints (no new query, no DB access in-agent); additive allow-list entry; no change to auth or the stream loop.
- Reuse/inheritance compliance: mirrors `codex_safe_edit_mcp.py` MCP pattern and reuses the executor registry; credentials remain in the FastAPI/executor layer.

### Reuse / Inheritance Review
- Table reuse: N/A (no UI table).
- Filter reuse: N/A.
- API/helper/query reuse: reuse `run_price_stock_lookup` and the internal FastAPI endpoints; reuse the stdio MCP pattern.
- Permission/session reuse: gateway tool allow/deny unchanged except the additive read-only tool; no new auth path.
- Loading/error/empty/export/pagination reuse: executor handles rendering; MCP passes through.
- Any exception and reason: none; the bridge must not add query logic.

### Acceptance Criteria
- AC1: the new MCP exposes a hard-coded static `TOOLS` allow-list of read-only names only (initially exactly `price_stock_lookup`), delegating to existing executors; a credential firewall on every output FAILS CLOSED (error, no partial) when it matches the credential pattern set. Proven by `test_only_readonly_tools_registered` and the adversarial `test_output_fails_closed_on_credential`.
- AC2: `cli_runner.ALLOWED_TOOLS` includes the new tool; DISALLOWED_TOOLS still denies Bash/Edit/Write; no `acceptEdits`/`bypassPermissions`.
- AC3 (gated by AC4): asking for the top 10 retail prices via the app returns real data through the tool, with no SQL/credentials in the output (server smoke).
- AC4 (BLOCKING PRECONDITION before AC3 smoke; user-owned in execution, but a hard gate this task cannot close past): the previously-leaked DB secret is rotated AND removed from the files the gateway agent can Read, then verified DETERMINISTICALLY (the grep exit status is the gate, not a human "looks clean" judgement — that human judgement is exactly what failed before). Two checks over the gateway repo root (cwd/OSHIMA_REPO_ROOT, pinned to the realpath repo by `cli_runner.build_env` — currently `/home/itcaohung/AI NEW`, where the leak was found in `app.py`/`api_server.py`):
  - (a) the exact rotated-out secret value (supplied out-of-band, never written into this doc) no longer appears: `grep -rIF "OLD_SECRET_VALUE" REPO_ROOT` returns nothing.
  - (b) connection-string / inline-DSN credential forms are absent: `grep -rInE "postgres(ql)?://[^ ]*:[^@ ]+@|PGPASSWORD|dbname=[^ ]*password=" REPO_ROOT` returns nothing. (The old `password\s*=` probe is dropped: it both misses DSN-embedded secrets and floods false positives.)
- AC4 residual risk (documented, NOT fully closed): the Read tool is NOT sandboxed to cwd — the incident transcript shows the agent Read absolute paths outside cwd (e.g. `/home/itcaohung/bravo/...`), so it can reach any file the OS user `itcaohung` can read. Repo-local removal therefore cannot guarantee zero filesystem secrets. Mitigations layered on top: (i) move the known secret to env (out of the repo), (ii) the `OSHIMA_STEERING`/system-prompt instruction never to emit credentials, (iii) the MCP's fail-closed credential redaction (AC1). If the exact secret cannot be rotated+removed before smoke, this task is BLOCKED.
- AC5: the data tool can be disabled deterministically by env `AI_CLI_DATA_TOOLS=0` (the tool name is then omitted from `ALLOWED_TOOLS`, so the agent cannot call it even though the MCP is listed in `.mcp.json` under `--strict-mcp-config`); unit-tested.

### Security Review
- Auth/session impact: none — gateway auth/routes untouched.
- Permission/role impact: adds one read-only tool to the allow-list; no write capability; DISALLOWED set intact.
- Input validation / schema: tool input is a natural-language query string passed to the executor; no shell, no SQL built in-agent.
- SQL injection / query safety: no SQL is constructed in the MCP or agent; the executor/FastAPI owns parametrized queries.
- XSS / HTML / markdown rendering: output is markdown text streamed as SSE tokens; no new HTML rendering introduced.
- CSRF/CORS: N/A (stdio MCP, no new HTTP surface on the gateway).
- Secret/token/log redaction: the MCP runs a credential pattern set (`postgres(ql)?://[^ ]*:[^@ ]+@`, `PGPASSWORD`, `dbname=...password=`) on every output and FAILS CLOSED on a match (error result, no partial stream); no prompt/output logging; credentials live only in the FastAPI/executor env. CRITICAL: because Read stays allowed, any secret left inside the repo is readable by the agent OUTSIDE the MCP — so AC4 (rotate + remove hard-coded secrets from `app.py`/`api_server.py` into env) is a BLOCKING precondition, not a user-owned side note.
- Upload/path traversal: no user-controlled filesystem path; the AI Agent dir comes from env.
- Audit/privacy: read-only data lookups only.
- Security test or N/A reason: `test_output_fails_closed_on_credential` (adversarial, mocked executor returns a fake DSN) + `test_only_readonly_tools_registered` + allow/deny assertions.

### Security / Permission Source Review
- Auth/session source evidence: `src/ai_cli_gateway/routes.py` and `security.py` not modified.
- Permission/role source evidence: `cli_runner.ALLOWED_TOOLS`/`DISALLOWED_TOOLS` change is additive and read-only; asserted by tests.
- User input fields: the query string only; passed to the executor, not to a shell.
- SQL/query construction evidence: no SQL in `src/ai_cli_gateway/data_read_mcp.py`; queries are owned by `/home/itcaohung/AI Agent` executors and the FastAPI at `localhost:9002`.
- XSS/rendering evidence: output is markdown text in SSE; no HTML sink added.
- Secrets/logging evidence: credentials stay in the FastAPI/executor env; the MCP fails closed on the credential pattern set and adds no logging. The previously leaked password hard-coded in `app.py`/`api_server.py` must be rotated and moved to env as a BLOCKING precondition (AC4), verified deterministically by the two greps (exact old value + DSN forms) before smoke. Residual: Read is not sandboxed to cwd (transcript shows reads of `/home/itcaohung/bravo/...`), so the MCP firewall + repo cleanup + the no-credentials steering are layered mitigations, not a single guarantee.
- Upload/path traversal evidence: AI Agent dir from env `OSHIMA_AI_AGENT_DIR`; no user path.
- Audit/privacy evidence: read-only lookups only.
- Blocking security risks: none if the credential-strip + read-only constraints hold (covered by tests).
- Reviewer conclusion required: important plan — a read-only CLI review should PASS before code edits.

### Test Plan
- Unit/API tests command: `python -m pytest src/ai_cli_gateway/tests` (pytest runs the unittest suite), covering the MCP read-only/no-credential tests and the `AI_CLI_DATA_TOOLS=0` disable test; also `python -m py_compile src/ai_cli_gateway/data_read_mcp.py src/ai_cli_gateway/cli_runner.py`.
- Typecheck/build: `python -m py_compile` on the new MCP and cli_runner.
- Precondition gate (AC4, before smoke) — run by the deploying operator, exit status is the gate: (a) `grep -rIF "OLD_SECRET_VALUE" REPO_ROOT` returns nothing (exact rotated-out value gone), and (b) `grep -rInE "postgres(ql)?://[^ ]*:[^@ ]+@|PGPASSWORD|dbname=[^ ]*password=" REPO_ROOT` returns nothing, where REPO_ROOT is the gateway cwd/OSHIMA_REPO_ROOT. Smoke is BLOCKED until both pass.
- Smoke: on server, ask the top-10-retail-prices question via the gateway; confirm real data returned and no SQL/credentials in journal/transcript.
- Docs-code drift gate: `python3 scripts/check_docs_code_drift.py --files src/ai_cli_gateway/data_read_mcp.py src/ai_cli_gateway/cli_runner.py --changed-docs src/ai_cli_gateway/EXPLANATION.md module_tasks/ai_cli_gateway.md`.
- Regression guard: existing 62 gateway tests still PASS.

### E2E Test Plan
- Playwright path: N/A — API/agent service, no browser/web UI.
- Visible evidence planned: server journal showing the chat 200 and a transcript where the agent calls the data tool and returns prices; unit test output.
- If N/A reason: native app + API only; device smoke plus unit tests are the evidence.

### Project Rule Gate
- module_tasks: T04 IN_PROGRESS in `module_tasks/ai_cli_gateway.md`.
- enterprise task metadata: `TaskStandard: enterprise-v1`; run `scripts/lint_task_metadata.py --strict`.
- wiki: none yet (build phase) — N/A.
- skill: `module_service_split` read; the MCP is a thin read-only bridge, not a new monolith.
- EXPLANATION.md: will document the data MCP and the no-credentials guarantee.
- Durable plan: this file.
- user approval: APPROVED 2026-06-13 — user said "code đi" after reviewer PASS. Code (MCP + cli_runner + tests) proceeds now; the AC4 precondition still gates the server deploy/smoke (AC3), not the code/unit-test step.
- check_task_ready: run `python scripts/check_task_ready.py` before code edits.
- File lock: backup + lock `cli_runner.py` and the new MCP file before edits.
- backup: `.backups/2026-06-13_ai-cli-gateway-data-read-mcp/`.
- Timezone gate: N/A (no time/date logic).
- Docs-code drift gate: see Test Plan.
- Regression/deploy gate: rerun gateway tests; restart `ai-cli-gateway.service` after server wiring.

### Rollback Plan
- Code rollback: revert the commit or restore from `.backups/2026-06-13_ai-cli-gateway-data-read-mcp/`.
- Server rollback: remove the tool from `.mcp.json` and `ALLOWED_TOOLS`; an env flag disables the MCP without redeploy.
- Service restart needed: `systemctl --user restart ai-cli-gateway`.

### Blast Radius
- Direct modules: ai_cli_gateway (tool allow-list); a new MCP script.
- Shared utils/configs: server `.mcp.json` gains one stdio MCP; env `OSHIMA_AI_AGENT_DIR`/FastAPI base.
- DB/API/public contract: no public contract change; data flows through existing FastAPI endpoints.

### Commit Plan
- Local commit message: `feat(ai_cli_gateway): read-only data MCP so the agent can investigate prices/stock without Bash or credential leaks (T04)`.
- Generated registry auto-commit: post-commit hook regenerates `module_tasks/_REGISTRY.md` if it changes.
- Push: no, unless the user asks.

### Plan Review Evidence
- Plan importance: important (SecurityImpact high, credential handling). A read-only CLI reviewer (Claude `-p --permission-mode plan`) should return PASS before code edits.
- Read Ledger (from the reviewer's PASS): module_tasks `module_tasks/ai_cli_gateway.md`; wiki — none yet for this module (build phase, N/A); skill `.claude/skills/module_service_split/SKILL.md`; source files `src/ai_cli_gateway/cli_runner.py`, `scripts/codex_safe_edit_mcp.py` (mirrored pattern), and the new `src/ai_cli_gateway/data_read_mcp.py`.
- Reviewer command (run before code): a read-only review over this plan, `module_tasks/ai_cli_gateway.md`, the `module_service_split` skill, and the exact files in the Code Touch Map, returning a Read Ledger then PASS or numbered blocking findings.
- Result: 2026-06-13 — independent read-only reviewer (Plan subagent) ran two passes. Pass 1 raised 5 blocking findings (weak AC4 grep; path conflation + Read-not-sandboxed; Scope-vs-AC4 contradiction; under-specified credential firewall + non-adversarial test; read-only not pinned). Pass 2 after fixes: all 5 RESOLVED, no new blocker — VERDICT: PASS. `--strict-mcp-config`/FORBIDDEN_FLAGS/allow-list claims verified against `cli_runner.py`.
- Blocking findings: none remaining (all 5 resolved); reviewer VERDICT is PASS and user approval is recorded above, so code may proceed. The AC4 precondition gates only the server deploy/smoke (AC3), not the code/unit-test step.

### Test Evidence
- Commands planned: pytest gateway suite; py_compile; server smoke.
- PASS output summary planned: tests PASS incl. read-only + no-credential assertions; py_compile OK; smoke returns prices with no leak.
- Docs-code drift evidence planned: MCP + cli_runner mapped to EXPLANATION.md + module_tasks.
- UI/data evidence planned: N/A (no UI) — transcript shows tool call + rendered prices.
- E2E screenshot/video path planned: N/A.

### Runtime State / Mutable Notes
- 2026-06-13: Root cause confirmed from transcript — agent found `oshima-business:stock-price` but had no executor (Bash denied), so it printed a psql command with the password from `app.py`/`api_server.py`. Reuse-first design chosen: thin read-only MCP over existing executors/FastAPI; credentials never reach the agent. Awaiting user approval before any code.
