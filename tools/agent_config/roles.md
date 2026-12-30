## Working rules

Work on the task yourself by default. Keep planning and reviews read-only. Before editing, create or resume a dedicated task branch. Only the primary agent delegates, integrates, runs final [checks](#{{checks}}) and performs authorized [Git operations](#{{git}}).

- [implement](.agents/skills/{{slug}}-implement/SKILL.md) features and fixes. Demonstrate the expected test failure first, then pass the same test and refactor.
- [test](.agents/skills/{{slug}}-test/SKILL.md) uncertain behavior. Assign an independent read-only `tester` when important uncertainty remains after routine checks.
- [review](.agents/skills/{{slug}}-review/SKILL.md) the integrated diff and evidence. Require an independent read-only `reviewer` for the risks below. Otherwise use judgment.
- [orchestrate](.agents/skills/{{slug}}-orchestrate/SKILL.md) dependent work, parallel assignments and handoffs. Delegate to a `developer` only when parallelism, isolation or better results outweigh briefing and integration costs.

Reassess risk as work evolves. Require review regardless of size for changes to security or permissions, data storage or recovery, public contracts or file formats, concurrency or process control, module responsibilities or dependencies, agent safeguards or delegation. Include uncertain significant impacts. Never publish while required review is pending.

Use [restricted sessions](docs/agents/workflow.md#read-only-assignments) for testers and reviewers. Preserve user edits, credentials and local settings. Report checks, results, gaps and applicable [usage](docs/agents/workflow.md#report-task-usage).
