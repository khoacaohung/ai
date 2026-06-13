# Project — I:/AI NEW

## Workflow Enforcement (Oshima Workflow Extension)

This repo enforces the Oshima standard workflow via three guard layers:

1. **Claude Code hooks** — `.claude/hooks/` (wired in `.claude/settings.json`)
2. **Git hooks** — `scripts/git-hooks/` (wired via `git config core.hooksPath`)
3. **MCP safe-edit server** — `scripts/codex_safe_edit_mcp.py` (wired in `.mcp.json`)

## Before Any Task

1. Read `module_tasks/{module}.md` → follow `> Wiki:` and `> Skill:` links.
2. Create/update task entry: `S: IN_PROGRESS`, scope, planned files, planned test.
3. Create plan at `docs/plans/YYYY-MM-DD-<slug>.md` using `docs/plans/_TEMPLATE.md`.
4. Report task + plan to user. Wait for approval.
5. Lock + backup modified files → `.backups/YYYY-MM-DD_<slug>/`.
6. Code.
7. Run E2E / unit tests. Self-clean test data.
8. STOP. Report to user. Wait for confirmation.
9. Update docs (EXPLANATION.md, SKILL.md ×2, DEPLOY_CHECKLIST.md, module_tasks/).
10. Commit.

## Rules

- DEV ≠ PROD: separate databases.
- NEVER `git pull`/`reset`/`stash` without user confirmation.
- Done with task → STOP, report, wait for confirmation.
- New module → read skill `module_service_split` first.
- Timezone code → read skill `timezone_calendar` first. Use UTC storage,
  tenant/project business timezone, user/tenant display timezone, and
  `.oshima-workflow/timezone_policy.json`; never use machine timezone as
  business truth.

## Key Scripts

- Gate scripts: `scripts/check_task_ready.py`, `scripts/check_plan_quality.py`, etc.
- Generator: `scripts/oshima_workflow/generate_module_tasks.py --src src --out module_tasks`
- Install check: `oshima-workflow/install.sh --check`
