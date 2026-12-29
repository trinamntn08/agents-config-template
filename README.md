# Agent configuration template

One configuration for **Codex**, **Claude Code** and **Antigravity**. Six agent roles and four shared skills.

## What you can do

- [Build a feature or fix a bug](.agents/skills/project-deliver-feature/SKILL.md) with one developer and focused tests.
- [Coordinate parallel work](.agents/skills/project-orchestrate/SKILL.md) across UI, application logic and shared tests.
- [Write a failing test](.agents/skills/project-tdd/SKILL.md) before implementing a change.
- [Request an independent review](.agents/skills/project-review-change/SKILL.md) of the diff, test results and compatibility risks.
- [Track time and token usage](docs/agents/workflow.md#report-task-usage) per agent and task.

## How the agents work together

```mermaid
flowchart LR
    accTitle: How the orchestrator assigns work
    accDescr: The primary agent assigns implementation and tests to ui-developer, core-developer and test-developer. It assigns independent read-only checks to ui-tester, domain-tester and change-reviewer.
    O(["<b>Orchestrator</b><br/>Primary agent"])

    subgraph DEV ["🛠️ Development"]
        direction TB
        UI["<b>ui-developer</b><br/>Interface & accessibility"]
        CORE["<b>core-developer</b><br/>Logic, APIs & storage"]
        TEST["<b>test-developer</b><br/>Acceptance tests"]
    end

    subgraph QA ["🔍 Verification & Review"]
        direction TB
        UIT["<b>ui-tester</b><br/>User experience"]
        DOMAIN["<b>domain-tester</b><br/>Business rules & data"]
        REVIEW["<b>change-reviewer</b><br/>Code & test evidence"]
    end

    O --> UI
    O --> CORE
    O --> TEST
    O --> UIT
    O --> DOMAIN
    O --> REVIEW

    classDef primary fill:#1e40af,stroke:#60a5fa,color:#fff,stroke-width:2px
    classDef developer fill:#14532d,stroke:#4ade80,color:#fff
    classDef reviewer fill:#581c87,stroke:#c084fc,color:#fff

    class O primary
    class UI,CORE,TEST developer
    class UIT,DOMAIN,REVIEW reviewer
```

- 🔵 **Orchestrator** — Assigns work, integrates changes and manages Git operations.
- 🟢 **Developers** — Implement changes and write tests.
- 🟣 **Testers and reviewer** — Check behavior and review changes with read-only access.

## Start a project

- **New project** — Select **Use this template** on GitHub, then clone and open the new repository.
- **Existing project** — [Add the agents](tools/agent_config/README.md#adopt-in-an-existing-repository) and keep your local rules.
- **Verify roles and permissions** — [Codex](docs/codex-setup.md) · [Claude Code](docs/claude-setup.md) · [Antigravity](docs/antigravity-setup.md)

## Customize the template

- Set the project name in [project.toml](docs/agents/project.toml). Keep `slug = "project"` for the default skill names.
- Review [Git exclusions](tools/agent_config/README.md#protect-local-files) before staging files. The checker flags tracked credentials by path and leaves them for manual review.
- Add build and test commands and Git rules outside the shared section in [AGENTS.md](AGENTS.md).
- Set [role responsibilities](docs/agents/project.md) and, for C++ projects, [formatting rules](tools/agent_config/README.md#format-c-code).
- After changing the profile, run `python tools/agent_config/generate.py` to sync all three clients. Start a fresh session.

## Check the configuration

Run from the project root with Git and Python 3.11+.

```sh
python tools/agent_config/generate.py --check
python tools/check_agents.py
python -B -m unittest discover -s tools -p 'test_*.py'
git diff --check
```

[GitHub Actions](.github/workflows/source-checks.yml) checks generated files, links, tests and whitespace on every push and pull request. The [installation test](tools/test_installed_project.py) stages a disposable project and runs its exported tests and offline release checks. Projects using a release lock should [add verification to their own CI](tools/agent_config/README.md#update-a-checkout).

To measure the cost of a Codex task report, run `python -B tools/benchmark_agent_usage.py` in the template. The benchmark uses synthetic sessions, checks token counts and worker attribution, and reports the median of three runs for each history size.

## Manage updates

- [Verify a pinned release offline](tools/agent_config/README.md#update-a-checkout).
- [Preview and apply updates](tools/agent_config/README.md#compare-and-update-projects) across projects.
- [Distribute releases](docs/release-distribution.md) through pull requests.

[Changelog](CHANGELOG.md) · [Credits and notices](docs/provenance.md)
