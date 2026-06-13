# Agents — I:/AI NEW

## Source Of Truth

Treat `CLAUDE.md` as the primary repo policy. This file maps those rules for
non-Claude-Code agents (Codex, GPT-based). When the two files diverge, follow
the stricter rule and sync both.

## Workflow (short form)

Every code change requires:
1. `module_tasks/{module}.md` entry `S: IN_PROGRESS` with enterprise-v1 metadata.
2. Approved plan at `docs/plans/YYYY-MM-DD-<slug>.md`.
3. Test evidence (pytest / Playwright / dry-run output).
4. Docs updated after user confirms correctness.

No plan → no code. The git pre-commit hook enforces plan quality and task closure.

## Gate Scripts (run directly when hooks are unavailable)

```
python3 scripts/check_task_ready.py --file <path>
python3 scripts/check_plan_quality.py --file docs/plans/<plan>.md
python3 scripts/lint_task_metadata.py --strict --files module_tasks/<module>.md
python3 scripts/check_task_closure.py --file module_tasks/<module>.md
python3 scripts/regression_guard.py --files <changed files...>
python3 scripts/check_docs_code_drift.py --files <impl...> --changed-docs <docs...>
```

## MCP Safe-Edit

Use the `bravo-safe-edit` MCP server for file edits when available. It enforces
timezone gate + task-closure gate before writing `module_tasks/*.md`.

Workspace root env: `AI_GOV_WORKSPACE_ROOT` (alias: `BRAVO_WORKSPACE_ROOT`).

## New Module Rule

Creating a new module/service/report with no existing `module_tasks/{module}.md`?
Read `.agent/skills/module_service_split/SKILL.md` BEFORE writing code.
Define service boundary: module folder owns logic; shared router stays thin proxy.

## Timezone Discipline

- Do not use server OS timezone, browser timezone, or a developer laptop timezone
  as business truth.
- Persist instants in UTC by default.
- Resolve business timezone from tenant/project policy.
- Resolve display timezone from user preference, then tenant/project policy.
- Browser timezone is display-only fallback if policy allows it.
- API timestamps for users MUST carry an explicit offset or `Z`.
- Default policy file: `.oshima-workflow/timezone_policy.json`.
- Oshima default business timezone is `Asia/Ho_Chi_Minh`; partners may change it.
- Before editing time/datetime code: `touch .test-state/timezone-skill-ack` or
  read `.agent/skills/timezone_calendar/SKILL.md`.
