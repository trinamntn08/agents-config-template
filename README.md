# Agent configuration template

Shared agent roles, skills and project rules for **Codex**, **Claude Code** and **Antigravity**.

## Features

- Shared skills for implementation, exploratory testing, review, orchestration and visual explanations. [Workflow guide](docs/agents/workflow.md#choose-the-workflow)
- Ask for a system, module or code-flow explanation. With Archify installed, the Explain skill opens an interactive diagram by default. Say text only to stay in chat. [Explanation skill](.agents/skills/project-explain/SKILL.md)
- Automatic task branch and worktree allocation with reusable build directories and handoffs. [Worktree guide](docs/agents/workflow.md#task-worktrees)
- Read-only sessions for independent testers and reviewers. [Role permissions](docs/agents/workflow.md#read-only-assignments)
- Time and token reporting for multi-agent work. [Usage guide](docs/agents/workflow.md#report-task-usage)
- Pinned configuration with offline verification and update previews. [Update guide](tools/agent_config/README.md#compare-and-update-projects)

## Agent roles

```mermaid
flowchart LR
    accTitle: Agent roles and responsibilities
    accDescr: The primary agent handles routine changes, delegates when needed, integrates work and runs final checks. The developer implements assigned code changes or tests. The read-only tester designs independent trials and assesses results. The read-only reviewer independently checks the final diff and test evidence.

    primary["<b>Primary agent</b><br/>Handles routine changes<br/>Delegates and integrates<br/>Runs final checks"]
    primary --> developer["<b>Developer</b><br/>Implements assigned<br/>code changes or tests"]
    primary --> tester["<b>Tester · read-only</b><br/>Designs independent trials<br/>and assesses results"]
    primary --> reviewer["<b>Reviewer · read-only</b><br/>Reviews the final diff<br/>and test evidence"]
```

[Role details](docs/agents/project.md)

## Get started

- **New project** — Select **Use this template** on GitHub, then clone and open your repository.
- **Existing project** — [Add the configuration to your repository](tools/agent_config/README.md#adopt-in-an-existing-repository).
- **Client setup** — [Codex](docs/codex-setup.md) · [Claude Code](docs/claude-setup.md) · [Antigravity](docs/antigravity-setup.md)

## Check the configuration

Run the [configuration checks](AGENTS.md#checks). This branch contains the untagged `v0.0.3` work-in-progress snapshot. To adopt a WIP snapshot, pin a reviewed commit from `main`. See [GitHub Releases](https://github.com/trinamntn08/agents-config-template/releases) for stable versions.

[Changelog](CHANGELOG.md) · [Snapshots, releases and migration](docs/release-distribution.md) · [Credits and notices](docs/provenance.md)
