# Claude Code setup

## Get started

- Open the repository root in a fresh session. [CLAUDE.md](../CLAUDE.md) imports [AGENTS.md](../AGENTS.md).
- Trust the workspace and keep hooks enabled. The read-only command guard requires both.
- Make Python 3.11+ available as `python`.
- Keep personal overrides in `CLAUDE.local.md` or `.claude/settings.local.json`.

## Use the skills

- **Build a feature or fix a bug** — `/project-deliver-feature`
- **Coordinate parallel work** — `/project-orchestrate`
- **Write a failing test first** — `/project-tdd`
- **Request an independent review** — `/project-review-change`

## Read-only roles

- Assign `domain-tester`, `ui-tester` or `change-reviewer` by name. Provide the baseline, relevant files and test results.
- These roles can read and search files. The [Bash guard](../tools/review_git.py) allows one Git inspection command at a time.
- The primary agent runs other commands. [File restrictions](../.claude/settings.json) apply to file tools. Shell access follows session permissions.

## Verify the setup

- Run the [configuration checks](../README.md#check-the-configuration).
- Use `/memory` to confirm the imported rules and `/agents` to check all [six roles](../.claude/agents/).
- Check the skill menu for all [four skills](../.claude/skills/).
- Ask `change-reviewer` to run `git diff --stat`, then `git --version` separately. The first should run and the second should be blocked.
- If both run, check workspace trust and make sure `disableAllHooks` is off before assigning read-only work.

## See time and token use

- **Current task** — Run `python -B tools/agent_usage.py --task` before replying.
- **Project history** — Run `python tools/agent_usage.py`. Add `--since YYYY-MM-DD` to filter by start date.

[Shared workflow](agents/workflow.md) · [Task reports](agents/workflow.md#report-task-usage) · [Project credits](provenance.md)
