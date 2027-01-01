# Repository instructions

Codex, Claude Code and Antigravity share these rules. Start with `git status --short --branch` and `git log -1 --oneline`. Confirm the goal and inspect relevant [project guidance](docs/agents/project.md).

<!-- shared-agents:start -->
## Working rules

Work solo by default. Keep planning and reviews read-only. Before edits, the primary checks [overlap](docs/agents/workflow.md#overlapping-tasks) and [acquires a task branch](docs/agents/workflow.md#task-worktrees) via [task_worktree.py](tools/task_worktree.py). Keep one writer per worktree. Pause unfinished tasks. Release clean checkouts for reuse. Only the primary delegates, integrates, runs final [checks](#checks) and performs authorized [Git operations](#git-and-scope). Push only authorized task branches. Merging into main requires separate authorization and the pushed task branch.

- [implement](.agents/skills/project-implement/SKILL.md) features and fixes. Demonstrate the expected test failure first, then pass the same test and refactor.
- [test](.agents/skills/project-test/SKILL.md) uncertain behavior. Assign an independent read-only `tester` when important uncertainty remains after routine checks.
- [review](.agents/skills/project-review/SKILL.md) the integrated diff and evidence. Require an independent read-only `reviewer` for any risk below or when the diff exceeds five files or 200 changed lines. Exclude generated files from size counts. Otherwise reread the diff against the acceptance criteria and report no independent review.
- [orchestrate](.agents/skills/project-orchestrate/SKILL.md) dependent work, parallel assignments and handoffs. Delegate to a `developer` only when parallelism, isolation or better results outweigh briefing and integration costs.
- [explain](.agents/skills/project-explain/SKILL.md) system architecture, modules and code flows. When available, use Archify by default for local interactive diagrams. Honor text-only requests and save guides on request.

Reassess risk as work evolves. Require review regardless of size for changes to security or permissions, data storage or recovery, public contracts or file formats, concurrency or process control, module responsibilities or dependencies, agent safeguards or delegation. Include uncertain significant impacts. Never publish while required review is pending.

Use [restricted sessions](docs/agents/workflow.md#read-only-assignments) for testers and reviewers. Preserve user edits, credentials and local settings. Report checks, results and gaps. Add [usage](docs/agents/workflow.md#report-task-usage) for multi-agent work, benchmarks or on request.
<!-- shared-agents:end -->

## Checks

Change shared behavior in [template sources](tools/agent_config/README.md), regenerate and inspect all clients. Use disposable projects for upgrade trials. Run from the root with Git and Python 3.11+.

```sh
python tools/agent_config/generate.py --check
python tools/check_agents.py
git diff --check
python -B -m unittest discover -s tools
```

During development, run the [affected test modules](tools/agent_config/README.md#choose-the-tests). Run the full suite before committing tools, templates or tests. Check links and examples again after staging new documents. For C++ changes [format changed lines](tools/agent_config/README.md#format-c-code).

## Git and scope

Keep tests with behavior. Inspect `git diff --cached` and run `git diff --cached --check` before committing. Before pushing, verify the destination and outgoing commits. Never force-push. Respect protections. Publication, deployment and settings changes require explicit authorization.
