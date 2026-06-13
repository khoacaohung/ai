# Plan Title

Status: DRAFT
Owner: <agent>
Created: YYYY-MM-DD
Module: <module_tasks slug>
Task: <module task heading/id>
PlanImportance: normal

<!--
Plan reading contract:
- User reads Part 1 only for review/approval.
- Agents use Part 2 only as the execution source.
- Cache-aware context: keep stable execution detail in Part 2 and put volatile logs/evidence/state near the end so Codex/Claude can reuse a stable prefix.
- Do not duplicate full implementation detail in both parts; Part 1 is a concise but review-complete Vietnamese brief.
- Part 1 must be understandable without reading Part 2. It must let the user judge whether the scope is right: current problem, target behavior, concrete defaults/examples, final output/data returned or displayed, data sources, in-scope/out-of-scope work, forbidden files/logic, main risk, business decision needing approval, and validation approach.
- Part 1 must not be only a short generic summary. Prefer specific URLs, API names, table names, dates, UI labels, and "wrong if..." bullets when scope confusion is likely.
- Do not delete any block below. If something does not apply, keep the block and write a concrete N/A reason.
- Empty labels, TODO/TBD, angle-bracket placeholders, and "fill after implementation" fail plan-quality checks for real plans.
- PlanImportance is mandatory for real plans: `normal` skips CLI reviewer but still requires deterministic plan-quality/readiness gates; `important` requires read-only CLI reviewer PASS before code. Missing or unknown values fail the gate.
- Before code edits, update Status to APPROVED/READY and fill Part 2 -> Project Rule Gate -> user approval with the concrete approval line/date.
-->

## Phần 1 - Tiếng Việt cho user (agent không dùng để code)

### Tóm tắt yêu cầu
- Hiện tại / vấn đề:
- Sau sửa / mục tiêu:
- Mặc định hoặc ví dụ cụ thể:
- Kết quả user thấy:

### Phạm vi làm
- Sẽ sửa backend:
- Sẽ sửa frontend/UI:
- Sẽ sửa test/docs:
- Nguồn dữ liệu / API / bảng sẽ dùng:
- Kết quả cuối cùng / dữ liệu đầu ra:
- Không làm:
- File/chức năng nhạy cảm cần tránh:

### Ngoài phạm vi và dấu hiệu sai cần chặn
- Sai phạm vi nếu:
- Sai logic nếu:
- Cần đổi scope trước khi code nếu user muốn:

### Rủi ro và bảo mật
- Rủi ro chính:
- Quyền / dữ liệu / bảo mật:
- Cần anh duyệt:

### Cách kiểm chứng
- Test chính:
- Kết quả mong muốn phải được test chứng minh:
- DEV/PROD:
- E2E hoặc lý do không cần E2E:

## Part 2 - English Agent Execution Spec (agent reads this section only)

### User Request / Goal
- User request:
- Goal:
- Success signal:

### Scope / Non-goals
- In scope:
- Out of scope:
- Modules/files that must not be touched:

### Existing Module Contract
- Parent page / route / process:
- Existing shared component/helper/query/API:
- Existing table/filter/export/pagination/permission pattern:
- Must reuse:
- Must not reimplement:
- Exception allowed only when:

### Current Code Reading
- Files read:
- Relevant function/class/component/block:
- Current behavior:
- Gap vs user request:

### Implementation Files
- [MODIFY] `path/to/file` - why this file changes.
- [NEW] `path/to/file` - why this file is needed.
- [DELETE] `path/to/file` - why deletion is approved.

### Code Touch Map
- `path/to/file`
  - Block: function/class/component/section to edit.
  - Action: exact change planned.
  - Reason: why this edit is needed.
  - Test: command or E2E path that proves this edit.

### Proposed Changes
For every modified file, include the function/class/block, old behavior, new behavior, and reason. Use a small diff snippet when useful.

### Proposed Code Delta
- File:
- Existing logic:
- New logic:
- Why this is the minimal correct change:
- Reuse/inheritance compliance:

### Reuse / Inheritance Review
- Table reuse:
- Filter reuse:
- API/helper/query reuse:
- Permission/session reuse:
- Loading/error/empty/export/pagination reuse:
- Any exception and reason:

### Acceptance Criteria
- AC1:
- AC2:
- AC3:

### Security Review
- Auth/session impact:
- Permission/role impact:
- Input validation / schema:
- SQL injection / query safety:
- XSS / HTML / markdown rendering:
- CSRF/CORS:
- Secret/token/log redaction:
- Upload/path traversal:
- Audit/privacy:
- Security test or concrete N/A reason:

### Security / Permission Source Review
- Auth/session source evidence:
- Permission/role source evidence:
- User input fields:
- SQL/query construction evidence:
- XSS/rendering evidence:
- Secrets/logging evidence:
- Upload/path traversal evidence:
- Audit/privacy evidence:
- Blocking security risks:
- Reviewer conclusion required:

### Test Plan
- Unit/API tests command or concrete N/A reason:
- Typecheck/build:
- Smoke:
- Docs-code drift gate: `python3 scripts/check_docs_code_drift.py --files <implementation files...> --changed-docs <docs evidence files...>` or concrete docs/process-only N/A reason. This gate is structural freshness evidence, not semantic proof.
- Regression guard:

### E2E Test Plan
- Playwright path: `tests/e2e/test-<module>-<feature>.spec.ts`
- User flow asserted, including concrete UI/data assertion:
- Source data expected: SQL/API/fixture value that the UI must show, or concrete N/A reason.
- Chrome MCP / console / network sanity: auxiliary only; cannot replace Playwright or Unit/API evidence.
- Visible evidence planned: `tests/e2e/__screenshots__/run_YYYYMMDD_HHMMSS/`
- If N/A, write a concrete docs-only/process-only reason here.

### Project Rule Gate
- module_tasks:
- enterprise task metadata: `TaskStandard: enterprise-v1` + `scripts/lint_task_metadata.py --strict`:
- wiki:
- skill:
- EXPLANATION.md:
- Durable plan:
- user approval:
- check_task_ready:
- File lock:
- backup:
- Timezone gate:
- Docs-code drift gate:
- Regression/deploy gate:

### Rollback Plan
- Code rollback:
- Data/schema rollback:
- Service restart needed:

### Blast Radius
- Direct modules:
- Shared utils/configs:
- DB/API/public contract:

### Commit Plan
- Local commit message:
- Generated registry auto-commit: if `module_tasks/_REGISTRY.md` changes after commit, `scripts/git-hooks/post-commit` regenerates it from `HEAD` and commits only that file with `BRAVO_REGISTRY_AUTOCOMMIT=1`.
- Push: no, unless user explicitly asks.

### Plan Review Evidence
- Plan importance: normal. CLI reviewer is not required for normal plans; deterministic `check_plan_quality.py` and `check_task_ready.py` gates still apply.
- For important plans only, reviewer: Claude CLI in read-only/plan mode is the default (faster than `codex exec`). Pick the model by plan complexity — complex / high-risk plan → `--model opus`; simple / low-risk plan → `--model sonnet`.
- Important plan review command (pipe the prompt via stdin — `--allowedTools` is variadic and would otherwise swallow it; run it in the background so you do not block on the ~5 min review):
  `printf '%s' "Independent reviewer. Read ONLY these, do NOT Glob/scan the repo: the plan docs/plans/YYYY-MM-DD-slug.md; its module_tasks/<module>.md + linked wiki + .agent/skills/<skill>/SKILL.md; and the exact source files listed in the Code Touch Map. Read the real code in those files and judge whether the plan is correct/complete/safe; use Grep only inside those exact files to verify blast-radius claims. Do NOT edit. Return Read Ledger first (module_tasks, wiki, skill, source files read), then PASS or numbered blocking findings with file:line." | claude -p --permission-mode plan --model opus --allowedTools Read Grep`
- Alternative (still accepted by the gate, but slower): `codex exec --sandbox read-only -C <REPO_ROOT> "review this plan, do not edit files, return PASS or blocking findings"`
- Read Ledger: required for important plans. Must list `module_tasks`, linked wiki, `.agent/skills/.../SKILL.md`, and exact Code Touch Map/source files read.
- Result: normal plan uses deterministic gates; important plan must record PASS before `check_task_ready.py` allows code edits.
- Blocking findings:

### Test Evidence
- Commands planned:
- PASS output summary planned, including Unit/API PASS and Playwright PASS when applicable:
- Docs-code drift evidence planned: mapped implementation files + relevant docs evidence, or concrete N/A reason.
- UI/data evidence planned: source value + UI assertion + stable artifact path, or concrete N/A reason.
- E2E screenshot/video absolute path planned:

### Runtime State / Mutable Notes
- Approval, review updates, command output summaries, and closure evidence belong here or in `Test Evidence`, after the stable execution spec above.
