# Antigravity setup

## Get started

- Open the repository root in a fresh session. Trust the workspace to load the [plugin](../.agents/plugins/project/plugin.json).
- Check [shared rules](../AGENTS.md) and [Antigravity instructions](../GEMINI.md).

## Use the skills

- **Build a feature or fix a bug** — `project-deliver-feature`
- **Coordinate parallel work** — `project-orchestrate`
- **Write a failing test first** — `project-tdd`
- **Request an independent review** — `project-review-change`

## Read-only roles

- Assign `domain-tester`, `ui-tester` or `change-reviewer` by name.
- They can read, search and report findings. They have no shell or editor.
- Give the reviewer the baseline, test results and a diff file covering all changes, including new files.

## Verify the setup

- Run the [configuration checks](../README.md#check-the-configuration). Confirm [six roles](../.agents/plugins/project/agents/) and [four skills](../.agents/skills/).
- **Optional CLI check** — Run `agy plugin validate .agents/plugins/project`, then `agy agents`.
- **Search check** — Ask `change-reviewer` to locate a known function. If it fails, check [tool names](../.agents/plugins/project/agents/change-reviewer.md) even if validation passed.

## See time and token use

- Use Antigravity's per-agent figures. Mark missing values unavailable. The local usage script only supports Codex and Claude Code.

[Shared workflow](agents/workflow.md) · [Task reports](agents/workflow.md#report-task-usage) · [Project credits](provenance.md)
