# repo_root
> Wiki: chưa có (tạo wiki khi làm module)
> Skill: module_service_split
> Files: CHECK_THEME.js, CRITICAL_DEBUG.js, add_dark_class.sh, api_client.py, api_server.py, app.py, app_code_backup.py, app_notes_backup_before_bge.py, appold.py, bge_embeddings.py, chat_logic.py, check_all_jobs.py, check_env.py, check_ip_notes.py, check_note_user.py, check_notes.py, check_notifications.py, check_parent_docs.py, check_task_13.py, check_vectorstore_notes.py, clean_all_jobs.py, clean_fact_map.py, clean_jobs.py, clean_pending_notifications.py, clean_task20_notifications.py, cleanup_missing_files.py, cleanup_scheduler_jobs.py, cleanup_test_data.py, code.py, codelogin.py, codeold.py, config.py, core_logic.py, core_logic_old_20251120_221250.py, create_sample_excel.py, create_text_only.py, data_layer.py, data_layer_postgres.py, database.py, delete_old_notes.py, delete_user_notes.py, demo_upload_file.py, diagnose.py, drop_apscheduler.py, embedding_config.py, embedding_provider.py, ensure_files_dirs.py, excel_direct.py, excel_standalone.py, excel_to_frappe.py, excel_with_images.py, file_manager.py, fix_embeddings.py, fix_embeddings_v2.py, fix_env.py, fix_utf8_encoding.py, helpers.py, init_task_acknowledgments.py, layout.py, main.py, manage.sh, migrate_task_status.py, migrate_to_postgres.py, note_api.py, note_manager.py, ocrm_api.py, old_app_notes.py, postgres_utils.py, rag_helpers.py, reminder_manager.py, restart_services.sh, run.py, run_api.sh, run_chainlit.sh, run_chainlit_production.sh, safe_print.py, scheduler.py, scheduler_jobs.py, setup_ubuntu.sh, sitecustomize.py, start.sh, sync.py, task_recurrence_scheduler.py, test_api_chat.py, test_api_streaming.py, test_build_rag_filter.py, test_classify_debug.py, test_compare_logic.py, test_dark_mode.js, test_env.py, test_fact_classify_issue.py, test_fact_dict_flow.py, test_fact_save_sequence.py, test_general_query.py, test_individual_tools.py, test_js.py, test_list_query.py, test_local_embedding.py, test_luu_thong_tin_direct.py, test_note_api.py, test_openai.py, test_product_search.py, test_rag_search.py, test_rag_tools_full.py, test_search_file.py, test_search_improvement.py, test_shared_data.py, test_shared_data_direct.py, test_sort_logic.py, test_task_update.py, test_tm.py, test_tool_modules.py, test_ui_connection.py, test_utf8_encoding.py, testcode.py, ui_chainlit.py, user_auth_postgres.py, vectorstore_utils.py, verify_fix.sh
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
- repo_root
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
