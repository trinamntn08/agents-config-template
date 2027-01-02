# Agent configuration history

## 0.1.0

- Publish the shared configuration from the 0.0.x snapshots as a stable release. Projects pinned to 0.0.x can [sync from the tag](docs/release-distribution.md#untagged-snapshots).
- Open interactive Archify diagrams by default for architecture, module and code-flow explanations when Archify is installed.
- Allocate and reuse isolated task worktrees while preserving compatible build outputs.

## 0.0.3 (WIP)

- Add a shared explanation skill for architecture, module responsibilities and code flows. An independent Python renderer opens a local HTML view with expandable module details. Save a project guide on request.

## 0.0.2 (WIP)

Untagged development snapshot. See [GitHub Releases](https://github.com/trinamntn08/agents-config-template/releases) for the published stable versions.

- Point the README at the current untagged snapshot and its update guide.
- Clarify untagged snapshot updates, read-only comparisons and stable-release distribution.
- Document Codex CLI compatibility for the read-only launcher and identify the public source repository in the shared guides.

## 0.0.1 (WIP)

- Rename the unreleased 3.0.0 candidate. Use reviewed commit pins for WIP updates and reserve stable distribution for official releases.
- Let the primary agent implement routine changes directly. Delegate to a developer when useful, a tester for unresolved behavior and a reviewer for consequential changes.
- Replace six specialist profiles with three roles. Use implement, test, review and orchestrate with on-demand references. Implementation includes test-first development.
- Keep routine solo replies brief and preserve detailed usage reports for benchmarks and requests.
- [Migrate pinned 2.x projects](tools/agent_config/README.md#upgrade-from-2x) explicitly. Preserve local instructions and settings.
- Reread a solo change against its acceptance criteria and report that it had no independent review. Require review above five files or 200 changed lines, generated files excluded.
- Use the task record as the one brief for testers and reviewers. Limit repeat review to the earlier findings and the correction. Escalate unresolved decisions after two rounds and keep mandatory review in force.
- Keep work on a dedicated task branch. Report usage only for multi-agent work, benchmarks or on request.
- Refuse Git arguments that name a path denied by a `Read` rule in read-only Claude roles.
- Find the Claude session log when a session started outside the project root. Accept short Windows names for the target registry.
- List the pinned files and project-specific generated paths in the release lock, both covered by its digest. Later snapshots can add shared paths without replacing a project file there. They list retired paths for manual removal before applying. Four-field 3.0.0 preview locks require [manual recovery](tools/agent_config/README.md#recover-a-preview-installation).

## 2.0.0

- Check Git exclusions during installation. Already tracked sensitive paths fail immediately. Existing pinned profiles have this release to add missing ignore rules. See [migration guidance](tools/agent_config/README.md#protect-local-files).
- Allow distinct project skills alongside the four managed skills and clarify separate push and merge authorization.
- Replace complete files during generation and sync. Check publication inputs against the prepared digest and mode, and compare enabled projects from the selected registry.
- Require a reviewer answer and a CLI supporting `--web-search disabled`. Add an offline installation test and a synthetic task report benchmark.

- Rename `ui-builder` to `ui-developer`, `domain-builder` to `core-developer` and `tdd-engineer` to `test-developer` across all three clients. Responsibilities, tool permissions and read-only roles stay the same.
- Existing projects need a [one-time manual migration](tools/agent_config/README.md#upgrade-from-2x) before automated updates can resume.

## 1.4.0

- Include time and token counts for each agent in the final reply to every task. Codex and Claude Code use the local task report. Mark missing measurements unavailable.
- Capture elapsed time and token counts for ephemeral Codex testers and reviewers with `--usage`. Keep the existing project reports and default launcher behavior.

## 1.3.1

- Verify automatic GitHub App distribution for SmartFlow Sandbox and SmartSmash.

## 1.3.0

- Provide the SmartFlow Sandbox clang-format 16 style for new projects and projects without a root formatting file. Preserve existing `.clang-format` and `_clang-format` settings on every update.
- Ask all three clients to check changed C++ lines before review. Sync leaves source files untouched.

## 1.2.0

- Require a dedicated branch before editing for each repository-changing task. After verification and review, commit and push the task branch, then merge it into `main` within the user's authorization.

## 1.1.0

- Publish a stable GitHub Release to propose a separate update PR for each enabled project. Preview or retry one project or both in Actions. Project owners decide when to merge.
- Verify the project's existing pin and managed files before preparing an update. Stop on drift, a downgrade or an unexpected branch. Reuse an identical open update on retry.
- Keep publication code and GitHub App credentials in the private template. Projects adopting this version from 1.0.0 update only the version and lock. Roles, skills and project policies are unchanged.

## 1.0.0

- Adopt the six shared roles and four skills for Codex, Claude Code and Antigravity. Projects keep their own skill prefixes and testing instructions.
- Distribute a reviewed snapshot from the private template. Projects verify the pinned tools, generated client files and shared instructions offline.
- Include the usage report for Claude Code and Codex. Project build commands, permissions, Git policy and client manifests remain local.
- During migration, replace `graph-tester` with `domain-tester` and `workspace-tester` with `ui-tester`. Move the corresponding project examples into the new sections. Follow [the adoption steps](tools/agent_config/README.md#adopt-in-an-existing-repository) before applying the first release.
