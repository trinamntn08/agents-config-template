# Project guidance

This template generates shared agent configuration. Edit [sources](../../tools/agent_config/README.md#what-to-edit) first. Use [root checks](../../AGENTS.md#checks) and keep the task record in `.tmp/`. Replace the examples below with local commands and compatibility constraints when adopting the template.

## developer

This template uses Python and Git. Run the root checks in the assigned checkout. For an application, document its configure, build and test commands, worktree-local build and install paths, shared cache and concurrent job limit here. See [incremental builds](workflow.md#incremental-builds).

For tool changes, use a temporary project and exercise the public CLI. Check normal and rejected inputs, file preservation and repeated runs. Keep generated output in sync. For an interface, verify the affected journey on the target platform. Use a separate tests-only assignment when shared acceptance cases benefit from independent authorship.

## tester

Propose a passing control and nearby failure. For example, on a disposable project confirm generation with `--check` passes. Change a generated description and confirm the same check reports drift without rewriting the edit. The primary agent runs these trials. Assess the observed results and report any missing evidence.

## reviewer

Check contracts, caller compatibility and failure recovery. Compare generated instructions, permissions and read-only restrictions across clients. Check local overrides, credential exclusions, release inventory and upgrade behavior. Review the final diff and tests, including any new files.
