# Repository instructions

Codex, Claude Code and Antigravity share these rules. See the [Codex](docs/codex-setup.md), [Claude Code](docs/claude-setup.md) and [Antigravity](docs/antigravity-setup.md) setup guides.

## Start here

- Confirm the requested outcome, branch, starting commit and existing edits with `git status --short --branch` and `git log -1 --oneline`. Preserve the user's work.
- Read the relevant parts of the [README](README.md) and [project instructions](docs/agents/project.md). Choose the [workflow](docs/agents/workflow.md#choose-the-workflow) by impact. Keep planning and review requests read-only.
- For dependent work or a session handoff, keep one [task record](docs/agents/handoff_template.md). Reconcile it with the current tree on resume.

## Repository map

| Area | Responsibility | Owner |
| --- | --- | --- |
| Interface code and its tests | User journeys, layout, copy and accessibility | `ui-developer` |
| Application logic and its tests | Data, integrations, persistence and error handling | `core-developer` |
| Shared acceptance cases | Cross-module tests and fixtures when explicitly assigned | `test-developer` |
| [Agent tools](tools/), [workflows](.github/workflows/) and [documentation](docs/) | Setup, checks and integration | Primary agent, with an assigned core developer for tool behavior |

Coordinate shared contracts, dependencies and build changes before splitting work. Give each file one writer. Add concrete ownership paths here as the project grows.

## Compatibility and behavior

Protect public interfaces and existing data. Specify migration and failure behavior before changing a format or contract. Use disposable inputs and isolated test environments. Keep credentials, private data and local client overrides out of source control and task records.

## Checks

For product changes, run the focused tests and relevant build, lint and integration checks documented by the project. Verify UI journeys on the affected platform. Report exact commands, results and any checks you could not run.

For changes to these instructions, roles, skills or tooling, run from the root with Git and Python 3.11+.

```sh
python tools/agent_config/generate.py --check
python tools/check_agents.py
python -B -m unittest discover -s tools -p 'test_*.py'
git diff --check
```

For documentation, verify links, examples and commands. The checker skips untracked notes. Recheck new documents once staged.

## Project roles and skills

<!-- shared-agents:start -->
[Choose the workflow](docs/agents/workflow.md#choose-the-workflow) by impact. For a standalone documentation edit that preserves meaning, such as a README typo, the primary agent works alone. Run the applicable checks and follow the Git rules. UI copy still belongs to `ui-developer`.

Before editing the repository, the primary agent creates and switches to a dedicated task branch. Resume the same branch for the same task. After verification and review, follow the [project Git rules](#git-and-scope) and the user's authorization for each action. Commit only within that scope. Push the task branch only when publication is authorized. Merging into `main` requires separate authorization and must use the pushed task branch.

At the end of every task, including read-only work, the primary agent runs `python -B tools/agent_usage.py --codex --task` in Codex or `python -B tools/agent_usage.py --task` in Claude Code. Include [task usage](docs/agents/workflow.md#report-task-usage) in the final reply. Show time and new input, cached input and output tokens for the primary agent and each worker, including separate launcher results. Mark missing measurements unavailable.

| Role | Assign | Codex | Antigravity | Claude Code |
| --- | --- | --- | --- | --- |
| `ui-developer` | All UI work, including copy, accessibility and interaction fixes | [.toml](.codex/agents/ui-developer.toml) | [.md](.agents/plugins/project/agents/ui-developer.md) | [.md](.claude/agents/ui-developer.md) |
| `core-developer` | Domain logic, APIs, integrations and data storage | [.toml](.codex/agents/core-developer.toml) | [.md](.agents/plugins/project/agents/core-developer.md) | [.md](.claude/agents/core-developer.md) |
| `test-developer` | Shared acceptance tests, reproductions and fixtures | [.toml](.codex/agents/test-developer.toml) | [.md](.agents/plugins/project/agents/test-developer.md) | [.md](.claude/agents/test-developer.md) |
| `domain-tester` | Read-only checks of business rules, data integrity and integrations | [.toml](.codex/read-only/domain-tester.toml) | [.md](.agents/plugins/project/agents/domain-tester.md) | [.md](.claude/agents/domain-tester.md) |
| `ui-tester` | Read-only checks of interactions, feedback and accessibility | [.toml](.codex/read-only/ui-tester.toml) | [.md](.agents/plugins/project/agents/ui-tester.md) | [.md](.claude/agents/ui-tester.md) |
| `change-reviewer` | Read-only review of an assigned diff and its evidence | [.toml](.codex/read-only/change-reviewer.toml) | [.md](.agents/plugins/project/agents/change-reviewer.md) | [.md](.claude/agents/change-reviewer.md) |

- For C++ sources and headers, [check changed lines with clang-format](tools/agent_config/README.md#format-c-code) before review. Follow the project's style and version. Keep unrelated lines, generated files and third-party code untouched.
- For every feature or bug fix, assign a UI or core developer to follow [TDD](.agents/skills/project-tdd/SKILL.md) and demonstrate the expected test failure before implementation. Require independent [review](.agents/skills/project-review-change/SKILL.md) of the final diff and test results before publication, except for a [very small fix](docs/agents/workflow.md#choose-the-workflow). Do not count a contributor's own check as a review.
- Use [delivery](.agents/skills/project-deliver-feature/SKILL.md) for focused work and [orchestration](.agents/skills/project-orchestrate/SKILL.md) for risky or dependent work, testing campaigns and handoffs. Follow the [repository map](#repository-map) for ownership and the [project instructions](docs/agents/project.md) for checks. Only the primary agent delegates, integrates, runs final validation and performs Git writes.
- Launch testers and reviewers with [read-only access](docs/agents/workflow.md#read-only-assignments). In Codex use `python -B tools/run_read_only.py --usage <role> "<assignment>"` in a separate session. Never substitute a writable agent. The primary agent runs trials requiring writes or UI control.
- Follow the [shared configuration procedure](docs/agents/workflow.md#maintain-this-setup). In projects with a release lock, run `python -B tools/agent_config/verify.py` and make shared changes in the private template. Keep role names, descriptions and instructions identical. Leave model selection to the client.
<!-- shared-agents:end -->

## Git and scope

Keep each change focused. Keep tests with the behavior they cover. Review the diff and check whitespace before committing. After staging, inspect `git diff --cached` and run `git diff --cached --check`.

Only the primary agent may perform Git writes within the user's authorization. This template grants no standing permission to publish, push, merge, deploy or change repository settings. Before an authorized push, verify the destination remote, branch and outgoing commits. Respect branch protections and preserve remote work. Never force-push.
