# Repository instructions

Codex, Claude Code and Antigravity share these rules. Start with `git status --short --branch` and `git log -1 --oneline`. Confirm the goal and inspect relevant [project guidance](docs/agents/project.md).

<!-- shared-agents:start -->
## Working rules

Work on the task yourself by default. Keep planning and reviews read-only. Before editing, create or resume a dedicated task branch. Only the primary agent delegates, integrates, runs final [checks](#checks) and performs authorized [Git operations](#git-and-scope).

- [implement](.agents/skills/project-implement/SKILL.md) features and fixes. Demonstrate the expected test failure first, then pass the same test and refactor.
- [test](.agents/skills/project-test/SKILL.md) uncertain behavior. Assign an independent read-only `tester` when important uncertainty remains after routine checks.
- [review](.agents/skills/project-review/SKILL.md) the integrated diff and evidence. Require an independent read-only `reviewer` for the risks below. Otherwise use judgment.
- [orchestrate](.agents/skills/project-orchestrate/SKILL.md) dependent work, parallel assignments and handoffs. Delegate to a `developer` only when parallelism, isolation or better results outweigh briefing and integration costs.

Reassess risk as work evolves. Require review regardless of size for changes to security or permissions, data storage or recovery, public contracts or file formats, concurrency or process control, module responsibilities or dependencies, agent safeguards or delegation. Include uncertain significant impacts. Never publish while required review is pending.

Use [restricted sessions](docs/agents/workflow.md#read-only-assignments) for testers and reviewers. Preserve user edits, credentials and local settings. Report checks, results, gaps and applicable [usage](docs/agents/workflow.md#report-task-usage).
<!-- shared-agents:end -->

## Checks

Change shared behavior in [template sources](tools/agent_config/README.md), regenerate and inspect all clients. Use disposable projects for upgrade trials. Run from the root with Git and Python 3.11+.

```sh
python tools/agent_config/generate.py --check
python tools/check_agents.py
python -B -m unittest discover -s tools -p 'test_*.py'
git diff --check
```

Check links and examples again after staging new documents. For C++ changes [format changed lines](tools/agent_config/README.md#format-c-code).

## Git and scope

Keep tests with behavior. Inspect `git diff --cached` and run `git diff --cached --check` before committing. Push only the authorized task branch after verifying destination and outgoing commits. Never force-push. Merging into main requires separate authorization and the pushed branch. Respect protections. Publication, deployment and settings changes require explicit authorization.
