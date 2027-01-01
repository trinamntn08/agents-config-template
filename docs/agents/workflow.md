# Shared agent workflow

## Choose the workflow

Use [AGENTS.md](../../AGENTS.md) for role selection and review triggers. Apply the smallest workflow that covers the request. Reassess whenever scope changes.

| Example | Action |
| --- | --- |
| Correct a README typo | Work alone and check wording, examples, links and whitespace. |
| Fix a private counting error | Use [implement](../../.agents/skills/project-implement/SKILL.md) with a regression test. |
| Add a routine feature across eight files | Implement it, then obtain [review](../../.agents/skills/project-review/SKILL.md) because of its size. |
| Keyboard focus remains uncertain | Use [test](../../.agents/skills/project-test/SKILL.md) with an independent tester. |
| Adjust a permission with complete test coverage | Obtain [review](../../.agents/skills/project-review/SKILL.md) even for a single line. |
| Migrate records with uncertain recovery | Assign both a tester and a separate reviewer. |
| Implement independent UI and data work | Agree on the contract, then [orchestrate](../../.agents/skills/project-orchestrate/SKILL.md) if splitting work helps. |

Only the primary agent delegates. When a worker is unavailable, the primary agent can implement directly. Never replace a restricted role with a writable worker. For a dependent task or handoff, use one [task record](handoff_template.md).

## Task worktrees

For each task, the primary agent sets up or assigns a dedicated worktree and branch before the first edit. Assign one writing session at a time. Start with `git worktree list` and check the current branch and status. Reuse a client-provided worktree if it is exclusive to that session. For a new task in a detached worktree, the primary agent creates its branch there. Resume an existing task worktree after handoff or after confirming the previous writer has stopped. Reconcile its [task record](handoff_template.md) and existing edits before resuming.

Check for [overlap](#overlapping-tasks) before choosing a base. For a new task, use the agreed base commit or the local default branch when no other base is specified. Choose an unused branch and a writable worktree path. For example, from the shared checkout:

```sh
git worktree add -b task/update-navigation ../project-update-navigation main
```

Each writer verifies its assigned path and branch and runs edits and task checks there. The primary agent performs Git writes in the relevant task worktree. Leave the shared checkout and other tasks' branches, staged changes and worktrees in place. If isolation is blocked, report the blocker before editing. Include the worktree path, branch, base and planned scope in the task record.

### Branch and handoff examples

Keep changes that should land together on one task branch. Give each separately deliverable task its own branch and worktree, even when one session handles several tasks in sequence.

| Situation | Example and action |
| --- | --- |
| One session, one simple task | Fix a README typo on one task branch and check the wording and diff. |
| One session, independent tasks | Fix a README link and an unrelated CLI error in separate worktrees and branches. Check each task independently. |
| One session, related changes with one outcome | Keep a bug fix, its regression test and its documentation on one branch so they land together. |
| One session, separate tasks with a dependency | Add a CLI option, then teach another tool to use it. Use separate branches and base the second on the agreed commit that adds the option. |
| Different sessions, independent tasks | Let one session update navigation while another fixes exports. Give each its own worktree and branch. |
| Different sessions, the same task | Keep one writer and give any read-only reviewer a fixed snapshot. After the first writer stops, an authorized successor can take over the existing worktree, branch and task record. |
| Different sessions, overlapping tasks | If two tasks change the same API, agree on a contract owner and an order before editing it. Keep separate branches and worktrees. Start dependent work from the agreed commit. |

## Overlapping tasks

Compare planned paths, shared contracts and generated outputs with other local worktrees and the team task or pull request records available to you. The worktree list only covers this local repository. Record the owner, scope and any dependency where collaborators can see them.

- Continue independent work in separate worktrees.
- For shared files or contracts, agree on exclusive paths or assign one owner and sequence the dependent work. Base a dependent task on the agreed commit. If ownership or order is unresolved, pause overlapping edits and continue any independent work.
- During authorized integration, resolve conflicts in the assigned worktree with the affected owners. Resolve shared template changes at the source, regenerate affected outputs, and run affected checks on the combined change. Apply the review rules to the integrated diff.

## Read-only assignments

Use a fresh session for each independent assignment. Put everything in one brief. A missing fact costs another session. Provide the stable candidate, expected behavior, relevant paths and verification evidence, or the [task record](handoff_template.md) that holds them. Keep client restrictions active.

- **Codex** requires a signed-in CLI, Python 3.11+ and MXC on Windows. From the project root run `python -B tools/run_read_only.py --usage tester "Design trials for the affected behavior."` or `python -B tools/run_read_only.py --usage reviewer "Review the staged diff against HEAD and supplied evidence."` Include the actual scope and evidence in the assignment. Keep restricted profiles outside the writable agents directory.
- **Claude Code** requires trusted workspace hooks and Python on PATH. The [command guard](../../tools/review_git.py) permits one Git inspection at a time and refuses paths that a `Read` rule denies. It cannot hide such a file from the diff of a whole commit, so keep secrets out of history. Stop if hooks are disabled.
- **Antigravity** restricts tools to reading, searching and reporting. Supply a complete diff file including new files.

## Exploratory testing

Use a noncontributing tester, who states the passing result of each trial. The primary agent runs builds, UI actions and checks requiring writes on disposable inputs. When a result is unclear, return the steps, observations and limits for assessment. Follow the [testing guide](testing.md). If a tester is unavailable, label self-checks and report the gap. Required review still applies.

## Review a change

Send a noncontributing reviewer the final diff including new files and the [task record](handoff_template.md). It holds the baseline, authors, acceptance criteria, the failing test with its passing rerun, results and gaps. Leave out implementation rationale. The reviewer must decline if they authored tests, code or integration changes. Switching roles within one session cannot establish independence.

Return findings to the owner. After corrections repeat affected checks. A fresh reviewer then checks the earlier findings and the correction. Review the complete diff again when a correction touches a review trigger. After two unsuccessful rounds, report unresolved findings and involve the user if a decision is needed. The review requirement still applies. Record the reviewer, revision and outcome. When required review is unavailable, leave a handoff with review pending and do not publish.

## Report task usage

Skip automatic usage reports for routine solo work. For a multi-agent task, include one compact summary with elapsed or estimated active time and new input, cached input and output tokens. For benchmarks or on request, show each agent separately.

- Codex uses `python -B tools/agent_usage.py --codex --task`. Include each separate launcher's usage line once.
- Claude Code uses `python -B tools/agent_usage.py --task`, including subagents.
- Antigravity uses client measurements.

Run once before replying. Mark missing measurements unavailable. Times can overlap. Do not sum active times or share raw prompts, logs or session identifiers.

## Maintain this setup

Follow the [shared configuration procedure](../../tools/agent_config/README.md). In a pinned project run `python -B tools/agent_config/verify.py`. Change shared rules in the source template and update projects through reviewed snapshots. Keep role text identical across clients and leave model selection to the client. Preserve local settings and apply [formatting checks](../../tools/agent_config/README.md#format-c-code) to changed C++ lines.
