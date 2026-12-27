# Agents config template

One set of roles and workflows for **Codex, Claude Code and Antigravity**. Each client reads its own committed files. The [generator](tools/agent_config/README.md) keeps them in sync, and GitHub Actions checks every push and pull request. Projects keep their local policies and can pin a reviewed release of the shared tools.

## Start a project

1. On GitHub, choose **Use this template → Create a new repository**, then clone your new repository. Open its root in your client. No generation step is needed to try the defaults.
2. In [project.toml](docs/agents/project.toml), set `project` to a display name such as `"Inventory Service"`. Keep `slug = "project"` for the same skill commands across repositories.
3. Edit [AGENTS.md](AGENTS.md) outside the shared markers. Add your folders, build and test commands, compatibility constraints and Git policy. Set concrete examples for each role in [project.md](docs/agents/project.md). Review [.claude/settings.json](.claude/settings.json) and the [plugin manifest](.agents/plugins/project/plugin.json).
4. With Git and Python 3.11+ on your path, regenerate and run the [checks](#check-the-configuration). Review the diff and commit the source and generated files together. Start a fresh client session.

```sh
python tools/agent_config/generate.py
```

For an existing repository, follow the [adoption guide](tools/agent_config/README.md#adopt-in-an-existing-repository) to preserve local instructions. For a different skill prefix, follow the [rename steps](tools/agent_config/README.md#change-the-skill-prefix) first.

## Release and maintain the standard

This repository is the source of truth for shared roles, skills and tools. Projects can pin different releases. See the [release history](CHANGELOG.md) and [ownership map](tools/agent_config/README.md#what-to-edit).

1. Change shared behavior here. Update [VERSION](tools/agent_config/VERSION) and the changelog for a new release. Regenerate, test and review the diff before publishing the commit and a matching tag such as `v1.0.0`.
2. From a clean checkout at the release commit, [preview, apply and compare](tools/agent_config/README.md#compare-and-update-projects) each project with the [sync command](tools/agent_config/sync.py). The [snapshot verifier](tools/agent_config/verify.py) defines the files intended for distribution. Review this list and the actual public diff for every release.
3. In each project, run `python -B tools/agent_config/verify.py` and the [configuration checks](#check-the-configuration). Commit the released tools, generated files and lock together. Project CI needs no template credentials.
4. After the projects merge, run [Compare project snapshots](.github/workflows/compare-projects.yml) in this repository against the release tag. Select one project for a staggered rollout or both when they share the release. The comparison reads the public default branches and uses the selected template revision.

A repository created with **Use this template** starts with a standalone copy. For a managed project, use the adoption procedure, keep the distributor and its tests in the private source repository, and add verification to project CI. Only the original template publishes releases of this standard.

## Try it

> Review the latest change without editing files. Ask the independent reviewer to check the behavior, tests and compatibility. List any missing evidence.

The [shared workflow](docs/agents/workflow.md) assigns each file to one writer. Builders demonstrate a failing test before implementing a feature or fix. Independent testers design trials. The primary agent runs commands that need writes and coordinates review. Publishing requires authorization.

| Role | Responsibility |
| --- | --- |
| `domain-builder` | Logic, APIs, integrations and data |
| `ui-builder` | Interface behavior, copy and accessibility |
| `tdd-engineer` | Shared acceptance tests and fixtures |
| `domain-tester` | Read-only checks of rules, data and integrations |
| `ui-tester` | Read-only checks of user journeys and feedback |
| `change-reviewer` | Independent read-only review of the diff and evidence |

The four [skills](.agents/skills/) cover focused delivery, orchestration, TDD and review. For example, use `$project-deliver-feature` in Codex or `/project-deliver-feature` in Claude Code.

- [Codex](docs/codex-setup.md) exposes three writers. Run testers and reviewers through the separate [read-only launcher](tools/run_read_only.py) with a signed-in Codex CLI.
- [Claude Code](docs/claude-setup.md) uses a command guard for the read-only agents. Verify workspace trust and hooks before relying on it.
- [Antigravity](docs/antigravity-setup.md) uses a workspace plugin with explicit tool lists.

## Check the configuration

Run these commands from the repository root. The test suite uses disposable fixtures and requires no API keys or client installations.

```sh
python tools/agent_config/generate.py --check
python tools/check_agents.py
python -B -m unittest discover -s tools -p 'test_*.py'
git diff --check
```

The [GitHub Actions workflow](.github/workflows/) checks the generator, client parity, tests and whitespace in the latest commit. Verify client discovery separately with the setup guides. The optional [usage report](tools/agent_usage.py) summarizes local Claude Code or Codex session logs. It runs only when invoked.

See [source credits and notices](docs/provenance.md).
