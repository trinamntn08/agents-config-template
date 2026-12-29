# Codex setup

## Get started

- Open the repository root in a fresh, trusted session. Codex reads [AGENTS.md](../AGENTS.md).
- Install Python 3.11+ and sign in to the Codex CLI. Keep the CLI on `PATH` outside the checkout.
- On Windows, use `codex.exe` with [Windows MXC](https://learn.chatgpt.com/docs/windows/windows-sandbox).

## Use the skills

- **Build a feature or fix a bug** — `$project-deliver-feature`
- **Coordinate parallel work** — `$project-orchestrate`
- **Write a failing test first** — `$project-tdd`
- **Request an independent review** — `$project-review-change`

## Read-only roles

- [Developers](../.codex/agents/) inherit session permissions. Keep [read-only profiles](../.codex/read-only/) out of the developer directory.
- Run the [launcher](../tools/run_read_only.py) separately for each `domain-tester`, `ui-tester` or `change-reviewer` assignment.
- Provide the baseline, changed files, expected behavior and test results. The primary agent handles writes.
- Each run uses your CLI account and skips user settings. Report failures. Never retry with write access.

```sh
python -B tools/run_read_only.py --usage change-reviewer "Review the staged diff against HEAD and flag missing tests."
```

## Verify the setup

- Run the [configuration checks](../README.md#check-the-configuration).
- Check for [four skills](../.agents/skills/) and three project agents — `ui-developer`, `core-developer` and `test-developer`.
- To inspect the launcher's startup report, omit `--usage` for a test run. Expect `sandbox: read-only` and `approval: never`.
- Confirm `codex exec --help` lists `--web-search` with `disabled`. A CLI that rejects the isolation options must be updated before use. An empty answer or incomplete event stream leaves the review pending. A complete answer with unavailable usage is still usable.

## See time and token use

- **Current task** — Run `python -B tools/agent_usage.py --codex --task` before replying. Report each launcher's `--usage` line separately.
- **Project history** — Run `python tools/agent_usage.py --codex`. Add `--since YYYY-MM-DD` to filter by start date.
- **Compressed logs** — Use Python 3.14+ or install `backports.zstd` on Python 3.11–3.13.

[Shared workflow](agents/workflow.md) · [Task reports](agents/workflow.md#report-task-usage) · [Project credits](provenance.md)
