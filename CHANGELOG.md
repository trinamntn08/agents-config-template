# Agent configuration releases

## 1.0.0

- Adopt the six shared roles and four skills for Codex, Claude Code and Antigravity. Projects keep their own skill prefixes and testing instructions.
- Distribute a reviewed snapshot from the private template. Projects verify the pinned tools, generated client files and shared instructions offline.
- Include the usage report for Claude Code and Codex. Project build commands, permissions, Git policy and client manifests remain local.
- During migration, replace `graph-tester` with `domain-tester` and `workspace-tester` with `ui-tester`. Move the corresponding project examples into the new sections. Follow [the adoption steps](tools/agent_config/README.md#adopt-in-an-existing-repository) before applying the first release.
