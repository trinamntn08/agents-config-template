# Shared agent workflow

- Confirm the goal, branch, starting commit and existing edits. Preserve the user's work.
- Keep planning and reviews read-only unless the user requests edits. For reviews, send the [independent reviewer](#review-a-change) the baseline, diff and evidence.
- Before editing, create or resume a task branch. Follow the [Git rules](../../AGENTS.md#git-and-scope) and [required checks](../../AGENTS.md#checks).

## Choose the workflow

Choose by impact. Switch workflows as scope grows. Never split work to claim an exception. If unsure, get a review.

- **Routine editorial edit** — Standalone documentation with unchanged meaning. Work alone. Check links, examples, formatting and the diff. Skip separate review and the task record.
- **Very small fix** — A few lines in one source file plus its test. The owner runs checks, rereads the diff and reports that no separate review took place.
- **Focused change** — Use [delivery](../../.agents/skills/project-deliver-feature/SKILL.md). One owner handles the change and tests. An independent reviewer checks the final diff and results.
- **Risky or dependent change** — Use [orchestration](../../.agents/skills/project-orchestrate/SKILL.md). Split ownership as needed. Run [exploratory tests](#exploratory-testing) and get independent review.

### Limits on exceptions

- Routine edits exclude UI copy, code, tests, configuration, instructions and public contracts.
- Very small fixes must leave data formats, recovery, public interfaces, execution, concurrency, process bridges, permissions, dependencies, build files and agent setup unchanged.
- Require [TDD](../../.agents/skills/project-tdd/SKILL.md) for all features and fixes, and independent review for all but very small fixes.

## Implement a change

- **Assign work** — Follow the [repository map](../../AGENTS.md#repository-map). Settle shared contracts and state first. Give each worker the baseline, dependencies, exclusive files or read-only scope, acceptance criteria, compatibility constraints and [checks](project.md).
- **Coordinate** — One writer per file, up to three workers at once. Run jobs that share ports, fixtures or build directories one at a time.
- **Test first** — For features, fixes and new checker behavior, a UI or core developer demonstrates the expected failure before implementation.
- **Shared tests** — When `test-developer` owns a case, confirm its expected failure before assigning dependent work. Repeat the same assertion after integration.
- **Verify** — Exercise the target platform. Update and check affected documentation. Report commands, results and unavailable checks to the reviewer and in the reply.
- **Handoffs and test campaigns** — Use orchestration. Use one [task record](handoff_template.md) in the project location for dependent work or handoffs. On resume, compare the recorded revision, edits and evidence with the checkout.

## Read-only assignments

Developers keep editing tools. Use restricted sessions for `domain-tester`, `ui-tester` and `change-reviewer`. If unavailable, report the gap. Never substitute a writable agent.

- **Codex** — From the root, run [the launcher](../../tools/run_read_only.py) once per assignment. It validates roles and disables approvals. Requires Python 3.11+, a signed-in Codex CLI and, on Windows, MXC.

  `python -B tools/run_read_only.py --usage <role> "<assignment>"`

- **Claude Code** — Trust the workspace and enable hooks or the [Bash guard](../../tools/review_git.py) will not run. It needs `python` on PATH. The named agent can read, search and run one permitted Git inspection command at a time.
- **Antigravity** — Select the named agent. It can read, search and report findings but has no shell. Supply a file path to the full diff, including new files.

### Who runs the checks

- **Testers** — Design cases and assess results independently.
- **Testers and reviewers** — Distinguish direct observations from supplied evidence.
- **Primary agent** — Run builds, UI actions and checks requiring writes. Return steps, inputs, observations and logs. Supply any missing baseline, paths and evidence.

## Exploratory testing

- **Select testers** — For risky changes, choose a tester who did not contribute. Assign both `domain-tester` and `ui-tester` when both areas change.
- **Missing tester** — Run feasible checks yourself. Label them as self-checks. Required review still applies.
- **Set the scope** — Give testers the same stable commit, diff including new files, build and platform. Specify a passing control, observable expectation and time or iteration limit.
- **Domain** — [Check expected results](project.md#domain-tester), rejections and retained data.
- **UI** — Compare [visible feedback](project.md#ui-tester) with actual state on the same input.
- **Isolate trials** — The primary agent uses separate scratch space, project copies and outputs per trial. Reuse the trial's isolated profile for restarts. Leave sources, Git index, personal profiles and external services untouched.
- **Run trials** — Vary one condition at a time. Stop on hangs, crashes or uncontrolled growth.
- **Report** — Even if all cases pass, list attempts, limits and gaps, including missing platforms or fixtures. Label observations by platform. Separate source-only evidence.
- **Findings** — Include the candidate, minimal input and steps, seed if relevant, frequency, expected and actual behavior, impact and confidence.
- **Retest** — The primary agent routes confirmed defects through TDD. Mark affected evidence invalid after edits. Repeat the original sequence on the corrected build with the same tester when available. Keep intermittent failures visible.

## Review a change

- Assign an independent, [read-only](#read-only-assignments) `change-reviewer`. Contributors, including test authors, must decline.
- Provide the base commit, stable diff including new files, authors, acceptance criteria, tests and results. Leave out the reasons behind implementation choices.
- The reviewer follows [project-review-change](../../.agents/skills/project-review-change/SKILL.md), requests missing evidence from the primary agent and reports each defect's location, trigger and impact.
- Return findings to the owner. Repeat verification and independent review after corrections. Record the reviewer, revision and outcome.
- If review is unavailable, leave a handoff with review pending. **Never publish while required review is pending.**

## Report task usage

The primary agent runs the [report](../../tools/agent_usage.py) from the root once per request, including questions, reviews and blocked tasks. Run it after all checks and assignments, just before replying.

- **Codex** — `python -B tools/agent_usage.py --codex --task` covers the latest turn and linked workers. Include each read-only launcher's separate usage line.
- **Claude Code** — `python -B tools/agent_usage.py --task` covers the latest request and its subagents.
- **Antigravity** — Use client measurements. The script cannot read these sessions.

End with one compact row per agent, including the primary. Label repeated roles separately.

- Show estimated active seconds and new input, cached input and output tokens. Label launcher times as elapsed seconds.
- Times can overlap. Avoid adding them. The snapshot excludes the final reply.
- Mark missing values unavailable and briefly explain why. Continue the task. Never guess, substitute project totals or share session IDs, prompts or raw logs.

## Maintain this setup

- **Shared files** — Edit the [private template](../../tools/agent_config/README.md) to change roles, tools, skills, shared instructions, workflow or handoff. Follow the [update procedure](../../tools/agent_config/README.md#compare-and-update-projects).
- **Project rules** — Keep local rules and folder ownership outside the shared markers in [AGENTS.md](../../AGENTS.md). Put role examples and commands in [project.md](project.md). Keep permissions and plugin metadata local.
- **Profile** — Set names, links, ignored paths and credential exclusions in [project.toml](project.toml). After changes, run `python tools/agent_config/generate.py` from the root.
- **Pinned releases** — Commit the tools and generated files for offline use. Run `python -B tools/agent_config/verify.py` to verify the locked snapshot.

Run from the root with Git and Python 3.11+. Stage new documents first. The [checker](../../tools/check_agents.py) skips untracked notes.

```sh
python tools/agent_config/generate.py --check
python tools/check_agents.py
python -B -m unittest discover -s tools -p 'test_*.py'
git diff --check
```

`--check` detects drift without writing. The checker verifies role parity and placement, tool restrictions, Claude's command guard, skill references and copies, links and paths. Verify client discovery and sandbox behavior separately.
