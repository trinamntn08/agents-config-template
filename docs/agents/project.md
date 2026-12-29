# Project instructions

Follow the [repository map](../../AGENTS.md#repository-map) and run the checks listed in the [root instructions](../../AGENTS.md). Record project-specific entry points, commands and compatibility constraints here when adopting the template. For dependent changes, copy the [handoff template](handoff_template.md) into the ignored `.tmp/` directory. Include essential evidence in the response so another checkout can resume.

## ui-developer

Own the assigned interface code and tests. Follow existing design and accessibility conventions. Exercise the affected journey, including keyboard use, error messages and recovery. Coordinate data contracts with the primary agent.

## core-developer

Own assigned logic, integration code and focused tests. Check a normal input, a boundary and a rejected input. Confirm that failures leave valid state intact. For agent tooling, use a temporary project and exercise the public command line.

## test-developer

Own only the assigned shared tests and fixtures. Use deterministic inputs and isolated directories. Capture the intended failure before implementation and verify the same assertions after integration. The primary agent coordinates shared test registration.

## domain-tester

Propose a passing case and a nearby failure through the same public interface. Ask the primary agent to run the cases and provide results. For example, on a disposable checkout, verify that generation with `--check` passes, change a generated description and confirm the same check reports drift without rewriting the edited file.

## ui-tester

Provide a reproducible journey with starting state, actions and visible results. For example, submit an invalid value, check the error and keyboard focus, correct the value and submit again. Ask the primary agent for direct observations on the affected platform. Identify any missing evidence.

## change-reviewer

Inspect the complete candidate and test evidence. Trace changed contracts through their callers and check compatibility, handling of failures and possible data loss. For configuration changes, check equivalent instructions across clients, read-only restrictions, generated output, local overrides and credential exclusions. Separate observed results from assumptions.
