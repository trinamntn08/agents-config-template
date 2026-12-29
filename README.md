# Agents config template

One set of roles and workflows for **Codex, Claude Code and Antigravity**. Each client reads its own committed files. The [generator](tools/agent_config/README.md) keeps them in sync, and GitHub Actions checks every push and pull request. Projects keep their local policies and can pin a reviewed release of the shared tools.

## How the agents work together

The **Orchestrator** plans the work, assigns tasks, integrates changes and verifies the final result.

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

- 🔵 **Orchestrator** — Coordinates work and manages Git operations.
- 🟢 **Developers** — Implement changes and write tests.
- 🟣 **Testers & reviewer** — Independently verify changes with read-only access.

Agents are selected as needed and can work in parallel.

## Start a project

1. On GitHub, choose **Use this template → Create a new repository**, then clone your new repository. Open its root in your client. No generation step is needed to try the defaults.
2. In [project.toml](docs/agents/project.toml), set `project` to a display name such as `"Inventory Service"`. Keep `slug = "project"` for the same skill commands across repositories.
3. Edit [AGENTS.md](AGENTS.md) outside the shared markers. Add your folders, build and test commands, compatibility constraints and Git policy. Set concrete examples for each role in [project.md](docs/agents/project.md). Review [.claude/settings.json](.claude/settings.json) and the [plugin manifest](.agents/plugins/project/plugin.json).
4. With Git and Python 3.11+ on your path, regenerate and run the [checks](#check-the-configuration). Review the diff and commit the source and generated files together. Start a fresh client session.

```sh
python tools/agent_config/generate.py
```

For an existing repository, follow the [adoption guide](tools/agent_config/README.md#adopt-in-an-existing-repository) to preserve local instructions. Projects on 1.x need a [one-time role migration](tools/agent_config/README.md#rename-the-developer-roles). For a different skill prefix, follow the [rename steps](tools/agent_config/README.md#change-the-skill-prefix) first.

## C++ formatting

New projects start with [SmartFlow Sandbox's clang-format style](.clang-format). Use clang-format 16 unless your project specifies another version. [Check changed lines](tools/agent_config/README.md#format-c-code) before review. Existing projects keep their own `.clang-format` or `_clang-format` during updates. Sync never reformats source files.

## Release and maintain the standard

This repository is the source of truth for shared roles, skills and tools. Projects can pin different releases. See the [release history](CHANGELOG.md) and [ownership map](tools/agent_config/README.md#what-to-edit).

1. Change shared behavior here. Update [VERSION](tools/agent_config/VERSION) and the [changelog](CHANGELOG.md). Regenerate, test and review the diff, including the [list of files that can leave this repository](tools/agent_config/verify.py).
2. Push the verified release branch and merge it into `main`. Tag the merged release and [preview the distribution](docs/release-distribution.md#preview-and-publish). Check each project's proposed files. Publishing the GitHub Release starts [Distribute agent release](.github/workflows/distribute-release.yml) for the [enabled projects](tools/agent_config/targets.toml).
3. Review each pull request and its project checks separately. Merge when ready. Each project verifies its pin offline and needs no template credentials.
4. After merging, run [Compare project snapshots](.github/workflows/compare-projects.yml) against the release tag. Select one project for a staggered rollout or all three when they share the release.

See the [GitHub App setup and recovery guide](docs/release-distribution.md) for one-time setup, retries and rollback. The [manual sync procedure](tools/agent_config/README.md#compare-and-update-projects) also works from a clean checkout of the tagged release.

A repository created with **Use this template** starts with a standalone copy. For a managed project, use the adoption procedure, keep the distributor and its tests in the private source repository, and add verification to project CI. Only the original template publishes releases of this standard.

## Try it

> Review the latest change without editing files. Ask the independent reviewer to check the behavior, tests and compatibility. List any missing evidence.

The [shared workflow](docs/agents/workflow.md) assigns each file to one writer. Developers demonstrate a failing test before implementing a feature or fix. Independent testers design trials. The primary agent runs commands that need writes and coordinates review. Publishing requires authorization.

The four [skills](.agents/skills/) cover focused delivery, orchestration, TDD and review. For example, use `$project-deliver-feature` in Codex or `/project-deliver-feature` in Claude Code.

- [Codex](docs/codex-setup.md) exposes three writers. Run testers and reviewers through the separate [read-only launcher](tools/run_read_only.py) with a signed-in Codex CLI.
- [Claude Code](docs/claude-setup.md) uses a command guard for the read-only agents. Verify workspace trust and hooks before relying on it.
- [Antigravity](docs/antigravity-setup.md) uses a workspace plugin with explicit tool lists.

## Task usage

The primary agent includes time and token usage for each agent in every final reply. This [workflow](docs/agents/workflow.md#report-task-usage) uses a local snapshot taken before the reply. Concurrent agents can work during the same second. Missing measurements appear as unavailable.

For project history, run `python tools/agent_usage.py --codex` for [Codex](docs/codex-setup.md#see-time-and-token-use) or `python tools/agent_usage.py` for [Claude Code](docs/claude-setup.md#see-time-and-token-use). Both accept `--since YYYY-MM-DD`. The [report](tools/agent_usage.py) reads local logs and saves nothing.

## Check the configuration

Run these commands from the repository root. The test suite uses disposable fixtures and requires no API keys or client installations.

```sh
python tools/agent_config/generate.py --check
python tools/check_agents.py
python -B -m unittest discover -s tools -p 'test_*.py'
git diff --check
```

The [GitHub Actions workflow](.github/workflows/) checks the generator, client parity, tests and whitespace in the latest commit. Verify client discovery separately with the setup guides.

See [source credits and notices](docs/provenance.md).
