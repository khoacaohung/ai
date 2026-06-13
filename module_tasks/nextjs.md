# nextjs
> Wiki: chưa có (tạo wiki khi làm module)
> Skill: module_service_split
> Files: NextJS/Scripts/Note/note_api.py, NextJS/next-env.d.ts, NextJS/next.config.ts, NextJS/src/app/api/auth/[...nextauth]/route.ts, NextJS/src/app/api/notes/categories/route.ts, NextJS/src/app/api/notes/classify/route.ts, NextJS/src/app/chat/page.tsx, NextJS/src/app/layout.tsx, NextJS/src/app/login/page.tsx, NextJS/src/app/notes/page.tsx, NextJS/src/app/page.tsx, NextJS/src/app/providers.tsx, NextJS/src/app/tasks/page.tsx, NextJS/src/components/chat/ChatFilePreview.tsx, NextJS/src/components/chat/ChatImageDisplay.tsx, NextJS/src/components/chat/SaveNoteModal.tsx, NextJS/src/components/chat/index.ts, NextJS/src/components/notes/ImageLightbox.tsx, NextJS/src/components/notes/ImageUploader.tsx, NextJS/src/components/notes/NoteCard.tsx, NextJS/src/components/notes/index.ts, NextJS/src/lib/auth/auth.ts, NextJS/src/lib/auth/ocrm-provider.ts, NextJS/src/lib/notes-api.ts, NextJS/src/types/next-auth.d.ts
> Status: active

> ⛔ MODULE MỚI: trước khi viết code BẮT BUỘC đọc skill `module_service_split` (.agent/skills/module_service_split/SKILL.md) để định nghĩa service boundary + thin aggregator. KHÔNG build standalone monolith. Nếu module này là service tách riêng, thêm `module_service_split` vào dòng `> Skill:`.

## Prompt-Cache Authoring Rule
- Keep the module header, wiki/skill/files, main flows, and mind map stable; these are the reusable context prefix for both Codex and Claude.
- Put the current `S: IN_PROGRESS` task near the top of `## Tasks`; long DONE/DEPLOYED history is audit context and should be read only when needed.
- Put mutable evidence, validation logs, user verification, artifacts, and limitations late in each task entry so volatile state does not disrupt the stable prefix.

## Main Flows
### F01: Main Flow (fill in)
- Summary: Mô tả ngắn flow này giải quyết việc gì
- Trigger: API / scheduler / thao tác UI nào khởi động flow
- Outcome: Kết quả cuối cùng hoặc trạng thái chốt
#### Step 1: Step (fill in)
- What: Bước này làm gì
- Files: path/to/file.py, path/to/file.tsx
- Substeps:
  - Việc con 1
  - Việc con 2

## Mind Map
- nextjs
  - Trang/Màn hình A `[path/to/page.tsx]`
    - Nút / Action 1 `[page.tsx:LINE]`
      - API: `METHOD /api/endpoint`
      - Condition: `permission=X` hoặc điều kiện nghiệp vụ
      - Handler: `path/to/handler.py:LINE`
      - Skill: `skill_name`
    - Nút / Action 2 `[page.tsx:LINE]`
  - Trang/Màn hình B

## Features
- [ ] Feature 1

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

### T01: [DONE] <short title>
- S: DONE | Created: YYYY-MM-DDTHH:MM+07:00 | Completed: YYYY-MM-DD | TaskStandard: enterprise-v1 | Priority: P2 | Type: feature | Size: M | Risk: R1 | AgentMode: assisted | Owner: <agent> | Reviewer: <person-or-N/A>
- BusinessImpact: medium | UserImpact: medium | Environment: dev | AffectedModules: <module slug> | Dependencies: none
- AcceptanceCriteria: AC1 passed; AC2 passed
- SecurityImpact: low | DataImpact: low | Rollback: revert commit <hash> or restore backup path
- E2ERequired: yes | E2EReason: user-facing flow | Plan: docs/plans/YYYY-MM-DD-<slug>.md | Evidence: command/path/commit proof, not pending
- Result: final output/data now returned or displayed, explicitly tied to the requested AcceptanceCriteria
- Validation: exact unit/API command PASS; typecheck/build PASS; Playwright UI/data assertion PASS when E2ERequired=yes; tests prove the original expected result, not only command execution
- Evidence: source data/API/SQL value plus final UI/API output value/assertion; Chrome MCP/console/network sanity is auxiliary only
- UserVerify:
- Docs:
- Real example: concrete URL/API response/table/card/row/số liệu proving the final result matches the original expected outcome
- Artifacts: stable screenshot/video/trace path for E2E tasks, or concrete N/A reason
- Limitations:
```

Enterprise field guide:
- `Priority`: `P0` outage/security/data-loss, `P1` production/customer-blocking, `P2` normal important work, `P3` docs/spike/cleanup.
- `Type`: `bug`, `feature`, `improvement`, `automation`, `refactor`, `docs`, `infra`, `support`, `spike`, `process`.
- `Risk`: `R0` docs-only, `R1` narrow behavior, `R2` API/data/workflow, `R3` money/permission/prod/data-loss.
- `SecurityImpact` / `DataImpact`: `none`, `low`, `medium`, `high`, `critical`.
- `E2ERequired`: `yes`, `no`, or `conditional`; `no` needs a concrete `E2EReason`. Chrome DevTools MCP debug session is NOT E2E evidence — only `tests/e2e/*.spec.ts` Playwright runs count. `E2EReason: debug-only via chrome-devtools-mcp` is only valid when the task touches NO logic (pure UI inspection / perf trace).
- Unit/API test evidence is required for logic/data tasks. If no unit/API test applies, write a concrete N/A reason such as docs-only, process-only, frontend-only with no pure helper, or no backend/API logic.
- For user-facing data tasks, Playwright must assert the actual UI value/table/card/row against source data or API response. Chrome MCP/console/network inspection is useful sanity evidence, not closure evidence by itself.
- `UserVerify`: concrete user confirmation line/date, or concrete N/A for process/docs-only work.
- `Docs`: exact `EXPLANATION.md`, `SKILL.md` (`.agent` and `.claude` mirrors), and wiki status. Use a concrete N/A reason for any doc that does not apply.
- Before marking a new task `DONE`/`DEPLOYED`, run `python3 scripts/check_task_closure.py --file module_tasks/{module}.md`. Git pre-commit also blocks staged task closures that are missing required closeout labels.

## Tasks
(no tasks yet)
