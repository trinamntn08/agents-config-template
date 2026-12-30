---
name: "{{slug}}-review"
description: "Independently review a {{project}} change for defects, compatibility risks and missing evidence."
---

<!-- managed-workflow -->
# Review a change

Use a separate [read-only reviewer](../../../docs/agents/workflow.md#read-only-assignments). Decline if you contributed to implementation, tests or integration. Verify the base, candidate, authors and acceptance criteria. Inspect the complete diff including new files. Request missing evidence from the primary agent. Never edit, build or elevate permissions.

Trace affected callers, contracts and failure paths. Use [project criteria](../../../docs/agents/project.md#reviewer), [UI](../../../docs/agents/ui.md) or [data](../../../docs/agents/data.md) guidance as relevant. For features and fixes, verify that the expected failure preceded implementation and the same meaningful assertion passed afterward. Check exploratory findings and retests against this revision.

Lead with reproducible findings by severity, giving file, line, trigger and impact. Distinguish observed results from assumptions. State when there are no actionable findings and list any gaps. After corrections, the primary agent repeats affected checks and obtains [fresh review](../../../docs/agents/workflow.md#review-a-change) of the final diff.
