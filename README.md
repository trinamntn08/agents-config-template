# Agent configuration template

One configuration for **Codex**, **Claude Code** and **Antigravity**. The primary agent implements routine changes directly. Three optional roles provide extra capacity, independent trials and review.

## Choose a workflow

| Request | Skill | Who gets involved |
| --- | --- | --- |
| Fix a private counting error | [Implement](.agents/skills/project-implement/SKILL.md) | The primary agent reproduces the failure, fixes it and reruns the test. |
| Investigate uncertain keyboard focus | [Test](.agents/skills/project-test/SKILL.md) | An independent `tester` designs trials. The primary agent operates the UI. |
| Change a permission rule | [Review](.agents/skills/project-review/SKILL.md) | A separate `reviewer` checks the final diff and evidence. |
| Split substantial interface and storage work | [Orchestrate](.agents/skills/project-orchestrate/SKILL.md) | A `developer` can own a separate part when coordination pays off. |

[Review triggers](AGENTS.md#working-rules) and [behavioral uncertainty](docs/agents/workflow.md#exploratory-testing) are independent. A migration with uncertain recovery calls for both a tester and a reviewer. Both use [restricted sessions](docs/agents/workflow.md#read-only-assignments). Only the primary agent delegates, integrates and performs authorized Git writes.

Read the specialist guides as needed for [UI and accessibility](docs/agents/ui.md), [data and recovery](docs/agents/data.md) or [tests and fixtures](docs/agents/testing.md).

## Start a project

- **New project** — Select **Use this template** on GitHub, then clone and open the new repository.
- **Existing project** — [Add the agents](tools/agent_config/README.md#adopt-in-an-existing-repository) and keep your local rules.
- **Verify roles and permissions** — [Codex](docs/codex-setup.md) · [Claude Code](docs/claude-setup.md) · [Antigravity](docs/antigravity-setup.md)

## Customize the template

- Set the project name in [project.toml](docs/agents/project.toml). Keep `slug = "project"` for the default skill names.
- Review [Git exclusions](tools/agent_config/README.md#protect-local-files) before staging files. The checker flags tracked credentials by path and leaves them for manual review.
- Keep [AGENTS.md](AGENTS.md) near 250–400 words. Put local rules outside the shared markers and detailed commands in [project guidance](docs/agents/project.md).
- Set [role responsibilities](docs/agents/project.md) and, for C++ projects, [formatting rules](tools/agent_config/README.md#format-c-code).
- After changing the profile, run `python tools/agent_config/generate.py` to sync all three clients. Start a fresh session.

## Check the configuration

Run from the project root with Git and Python 3.11+.

```sh
python tools/agent_config/generate.py --check
python tools/check_agents.py
git diff --check
python -B -m unittest discover -s tools
```

The first three commands take about a second. The suite takes much longer, so [choose the tests](tools/agent_config/README.md#choose-the-tests) while iterating.

[GitHub Actions](.github/workflows/source-checks.yml) checks generated files, links, tests and whitespace on every pull request and push to `main`. It runs on Linux and Windows. The [installation test](tools/test_installed_project.py) stages a disposable project and runs its exported tests and offline release checks. Projects using a release lock should [add verification to their own CI](tools/agent_config/README.md#update-a-checkout).

To measure the cost of a Codex task report, run `python -B tools/benchmark_agent_usage.py` in the template. The benchmark uses synthetic sessions, checks token counts and worker attribution, and reports the median of three runs for each history size.

See [task usage](docs/agents/workflow.md#report-task-usage) for per-agent reporting and the [delegation benchmark](docs/agents/benchmark.md) for a comparison of the root instructions.

## Manage updates

**v0.0.1 is a work in progress.** Pin the reviewed commit on `main`. Each new shared snapshot increments the patch number (`v0.0.2`, `v0.0.3`, …). Keep these snapshots untagged and use a separate reviewed pull request for each adopting project.

- [Migrate an existing 2.x project](tools/agent_config/README.md#upgrade-from-2x) once.
- [Verify a pinned release offline](tools/agent_config/README.md#update-a-checkout).
- [Preview and apply updates](tools/agent_config/README.md#compare-and-update-projects) across projects.
- [Distribute future stable releases](docs/release-distribution.md) through pull requests.

[Changelog](CHANGELOG.md) · [Credits and notices](docs/provenance.md)
