# Maintain the shared configuration

The private `trinamntn08/agents-config-template` repository owns shared behavior. A project with `docs/agents/template.lock.toml` uses a reviewed snapshot. Edit shared files in the template. Projects can change their own instructions, profile and permissions independently.

## What to edit

| Change | Owner and file |
| --- | --- |
| Role behavior and the common section of the root instructions | Template [roles.toml](roles.toml) and [roles.md](roles.md) |
| Skill text, shared workflow, handoff, client imports and Codex settings | Template [skills/](skills/) and [files/](files/) |
| Client formats and tool lists | Template [generator](generate.py) |
| Default C++ style for new projects | Template [clang-format settings](files/.clang-format.in) and the template's root copy |
| C++ style after adoption | Project root `.clang-format` or `_clang-format` |
| Checker, read-only launcher, command guard, usage reports and their tests | Template [tools/](../) |
| Paths, build, compatibility and Git rules | Project [AGENTS.md](../../AGENTS.md) outside the marked section |
| Role-specific examples and commands | Project [instructions](../../docs/agents/project.md) |
| Name, skill prefix, heading anchors, local paths and credential exclusions | Project [profile](../../docs/agents/project.toml) |
| Client permissions, plugin metadata, CI and setup guides | Project [.claude/settings.json](../../.claude/settings.json), [plugins](../../.agents/plugins/) and local configuration |

The renderer substitutes `{{project}}`, `{{slug}}`, `{{checks}}` and `{{git}}` from the target profile. Keep the two shared-agents markers on separate lines. Each skill is rendered in full to both client skill directories.

## Format C++ code

Use the project's clang-format version, or clang-format 16 by default. The shared style uses four spaces, Allman braces and a 120-column limit. It preserves include order. Only C++ work requires the formatter.

Check a new file in full. For an existing file, check the changed line ranges. Replace the example paths and line numbers with those in your diff. Repeat `--lines` for multiple ranges in one file.

```sh
clang-format --version
clang-format --style=file --dry-run --Werror src/new.cpp
clang-format --style=file --dry-run --Werror --lines=12:18 src/existing.h
```

To apply the fixes, replace `--dry-run --Werror` with `-i` and keep the same ranges. Inspect the diff for changes outside your work and repeat the check. Report the version and any checks you could not run.

Generation and release sync install the default only when both root filenames are absent. They leave existing settings and source files alone. Customize the root file in your project. The release lock protects the shared default under `tools/agent_config/files/`. If both root files are missing, `--check` reports the missing default and generation restores it.

## Update a checkout

Use Git and Python 3.11+ at the project root. Changes to ordinary local guidance need no generation. After a profile change, regenerate the client files and inspect the diff.

```sh
python tools/agent_config/generate.py
python tools/agent_config/generate.py --check
python tools/check_agents.py
python -B -m unittest discover -s tools -p 'test_*.py'
git diff --check
```

In every project with a lock, also run the following command locally and in CI.

```sh
python -B tools/agent_config/verify.py
```

In a pinned project, add these steps to a checkout job with Git and Python 3.11+ available. Run verification unconditionally so a deleted lock fails the job.

```yaml
- name: Verify the pinned agent release
  run: python -B tools/agent_config/verify.py
- name: Check client settings and project rules
  run: python -B tools/check_agents.py
- name: Run installed tests
  run: python -B -m unittest discover -s tools -p 'test_*.py'
```

The [verifier](verify.py) checks the pinned tools and generated output without fetching anything. It catches accidental edits. A maintainer can confirm the snapshot against the actual template revision using the [release comparison](#compare-and-update-projects). Keep access tokens out of project CI.

Stage new documentation before relying on the link check. Confirm [read-only assignments](../../docs/agents/workflow.md#read-only-assignments) in the clients. The generator never removes files. Review unexpected roles before continuing.

Projects can add local skills in either client directory. Use a distinct directory and a simple top-level name such as `name: service-build` in the Markdown frontmatter. The checker recognizes common scalar forms of this field and checks for managed names and old generated copies. It does not validate general YAML or client discovery. Keep the four generated skills in both directories and remove obsolete generated copies when changing the prefix. The restrictions on role files still apply.

## Protect local files

For a new installation, set `git_protection = true` in the [project profile](../../docs/agents/project.toml). Merge these rules into the project's root `.gitignore` before staging any project files. Preserve other project rules.

```gitignore
.env
.env.*
!.env.example
*.pem
*.key
secrets/
CLAUDE.local.md
.claude/settings.local.json
.gemini/settings.local.json
.codex/config.local.toml
.codex/auth.json
```

Run `python -B tools/check_agents.py` before and after staging. It tests representative file names against project rules. Personal Git exclusions cannot satisfy the check. For existing pinned projects whose profiles lack `git_protection`, release 2.0.0 warns about missing rules. Fix the rules and set the field to true. Later releases fail the check if the rules are still missing.

**Tracked sensitive paths fail immediately**, even on an upgrade and even when Git now ignores those names. The checker lists matching index paths for manual review. It does not inspect their contents or change the index. This check cannot find secrets embedded in other files or remove anything from history.

Keep only placeholders in `.env.example`. For an intentionally versioned file such as a public test key, document the reason and add an exact path to the top level of the profile, for example `git_exceptions = ["tests/public.key"]`. Wildcards and directory exceptions are invalid. This setting does not change Git's ignore rules or the client's read permissions.

## Adopt in an existing repository

Work on a clean branch and review any existing setup before the first sync. A release can replace files at managed paths. Keep valuable local behavior in the project instructions.

1. Prepare the root instructions with one shared marker pair. Keep the project map, checks and Git policy. Set up the [profile](../../docs/agents/project.toml), [Git exclusions](#protect-local-files), [role instructions](../../docs/agents/project.md), client setup guides and local permissions. Copy the template's `docs/provenance.md` and `docs/notices/smartsmash.txt` together. Adapt the setup links to your README.
2. Keep the plugin manifest under the project slug. Match the profile's checks and Git anchors to the headings in AGENTS.md. Merge the agent checks into the project's CI while preserving its build jobs.
3. For an older installation, inspect the restricted profiles for `graph-tester` and `workspace-tester`. Use `git mv` to rename them to `domain-tester` and `ui-tester` respectively in `.codex/read-only/`, `.claude/agents/` and the project's Antigravity plugin agents directory. Leave the six staged renames unmodified until sync. Rename the corresponding headings and command examples in the local guides. Never leave a second profile in a writable location.
4. If the project has 1.x developer profiles, [rename them](#rename-the-developer-roles) before sync. From the private template, [preview and apply the release](#compare-and-update-projects). Validate the resulting project, review the complete diff including new files and confirm that local rules survived.

## Rename the developer roles

Projects upgrading from 1.x need one manual update. The generator rejects obsolete profiles and automated releases cannot rename project-owned headings. New projects can skip this step.

1. Start on a clean project branch. For a pinned project, run `python -B tools/agent_config/verify.py` before making changes. Review the old profiles and confirm the new paths are free.
2. From the **project root**, stage the nine renames. This Git Bash example uses the default plugin slug. Replace `project` with the slug from `docs/agents/project.toml` if needed.

```sh
for dir in .codex/agents .claude/agents .agents/plugins/project/agents; do
  ext=md
  if [ "$dir" = .codex/agents ]; then ext=toml; fi
  git mv "$dir/ui-builder.$ext" "$dir/ui-developer.$ext"
  git mv "$dir/domain-builder.$ext" "$dir/core-developer.$ext"
  git mv "$dir/tdd-engineer.$ext" "$dir/test-developer.$ext"
done
```

3. Keep the staged profiles unmodified and uncommitted. From a clean checkout of the **new template release**, [preview, apply and check the update](#compare-and-update-projects). Sync regenerates the profiles and the shared section of AGENTS.md.
4. In the project, apply the same three renames to the headings in `docs/agents/project.md`, the local sections of AGENTS.md, setup guides and saved prompts. Keep the three read-only roles unchanged. Stage the complete update, [run the checks](#update-a-checkout) and review the diff before committing. Restart the clients to load the new names.

Merge the migration as one change. Future releases can use automated distribution again. To roll back across the rename, revert the entire migration together.

## Change the skill prefix

Keep the existing slug unless you deliberately want to rename the commands. For a fresh project using the default slug, first confirm that the new paths are free. The example uses Git Bash.

```sh
git mv .agents/plugins/project .agents/plugins/inventory
for client in .agents .claude; do
  for skill in deliver-feature orchestrate review-change tdd; do
    git mv "$client/skills/project-$skill" "$client/skills/inventory-$skill"
  done
done
```

Set `slug = "inventory"` in the profile and `"name": "inventory"` in the moved plugin manifest. Update the plugin links and skill examples in the root README and client setup guides. Run the [update commands](#update-a-checkout). Inspect staged and unstaged changes for any remaining old directories, then stage the regenerated files with the renames.

## Compare and update projects

Only maintainers with template access need this step. Use a clean checkout of the reviewed release in the private repository. Run these commands from its root, substituting the actual paths of one or more initialized projects.

```sh
python -B tools/agent_config/sync.py --dry-run ../SmartFlow-Sandbox ../SmartSmash
python -B tools/agent_config/sync.py --apply ../SmartFlow-Sandbox ../SmartSmash
python -B tools/agent_config/sync.py --check ../SmartFlow-Sandbox ../SmartSmash
```

Preview lists proposed changes. Apply updates the managed tools, rendered clients, common instructions and lock. Check reports differences without writing. Review, test and commit each project's update separately. The lock records the source, version, full commit and SHA-256 digest. The template's distribution script stays in the private repository.

Generation and sync replace files individually. Sync writes the lock last. After an interruption, inspect the reported projects and preview the same release again. Retry the incomplete and pending projects. If sync reports a local edit, reconcile it manually before retrying. Completed files can remain in place. Check each resulting project with the [local and CI checks](#update-a-checkout).

To check an older project, use its locked commit in a separate clean template checkout. To roll back, revert the project's update commit or apply the previous release, then repeat both sets of checks. Review obsolete files and role migrations separately.
