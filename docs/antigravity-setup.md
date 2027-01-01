# Antigravity setup

## Get started

- Open the repository root in a fresh session. Trust the workspace to load the [plugin](../.agents/plugins/project/plugin.json).
- Check [shared rules](../AGENTS.md) and [Antigravity instructions](../GEMINI.md).

## Use the skills

- Implement a feature or fix with a failing test first using `project-implement`.
- Investigate uncertain behavior using `project-test`.
- Request independent review using `project-review`.
- Coordinate parallel work or handoffs using `project-orchestrate`.
- Ask `project-explain` to explain architecture or a module. Request a local view to expand module details.

## Read-only roles

- Assign `tester` or `reviewer` by name.
- They can read, search and report findings. They have no shell or editor.
- Give the reviewer [one complete brief](agents/workflow.md#read-only-assignments) and a diff file covering all changes, including new files.

## Verify the setup

- Run the [configuration checks](../README.md#check-the-configuration). Confirm [three roles](../.agents/plugins/project/agents/) and [five skills](../.agents/skills/).
- **Optional CLI check** — Run `agy plugin validate .agents/plugins/project`, then `agy agents`.
- **Search check** — Ask `reviewer` to locate a known function. If it fails, check [tool names](../.agents/plugins/project/agents/reviewer.md) even if validation passed.

## See time and token use

- Use Antigravity's per-agent figures. Mark missing values unavailable. The local usage script only supports Codex and Claude Code.

[Shared workflow](agents/workflow.md) · [Task reports](agents/workflow.md#report-task-usage) · [Project credits](provenance.md)
