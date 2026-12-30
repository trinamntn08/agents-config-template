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

Work on a clean branch and review any existing setup before the first sync. Initial sync refuses conflicting files at managed paths. Move local behavior into project-owned instructions first. Keep local skills under distinct names.

1. Prepare the root instructions with one shared marker pair. Keep the project map, checks and Git policy. Set up the [profile](../../docs/agents/project.toml), [Git exclusions](#protect-local-files), [role instructions](../../docs/agents/project.md), client setup guides and local permissions. Copy the template's `docs/provenance.md` and `docs/notices/smartsmash.txt` together. Adapt the setup links to your README.
2. Keep the plugin manifest under the project slug. Match the profile's checks and Git anchors to the headings in AGENTS.md. Merge the agent checks into the project's CI while preserving its build jobs.
3. Keep the lock and shared tools out of the initial setup. Sync creates them together. Commit the prepared files and [preview the release](#compare-and-update-projects). Resolve collisions in a separate change before applying it. Stage the generated files, run the checks and review the complete diff. For pinned installations, follow the upgrade procedure below.

## Upgrade from 2.x

Use a separate clean branch of the adopting project. Keep its existing release pinned until ready. The 3.x template changes role and skill names, so normal distribution cannot perform this upgrade. For 1.x projects, complete the migration with the 2.0.0 template and its instructions first.

1. In the project, verify the existing pin with `python -B tools/agent_config/verify.py`. Check [Git protection](#protect-local-files) and resolve missing exclusions before upgrading. Record the starting commit.
2. From the clean, committed 3.x template run `python -B tools/agent_config/sync.py --dry-run ../project`. Inspect the proposed retirements. Preserve any custom files that conflict with new names in a separate change. Do not edit the installed snapshot.
3. In the project, use `git rm -- <reviewed-paths>` only for the listed obsolete files. For the standard 2.0.0 snapshot this covers 18 client profiles, six rendered skills and three skill templates. Keep the existing orchestrate skill. Leave the retirements staged and all other files clean.
4. From the template, repeat the preview and inspect the pending outputs. Run `python -B tools/agent_config/sync.py --apply --migrate-v2 ../project`. Sync does not remove files or rewrite project-owned headings.
5. Update the project's own instructions, setup guides, examples, plugin description and saved prompts using the table. Preserve local settings and keep the existing slug. Merge relevant guidance under the three role headings in [project.md](../../docs/agents/project.md).

| Old names | New name |
| --- | --- |
| ui-developer, core-developer, test-developer | developer |
| domain-tester, ui-tester | tester |
| change-reviewer | reviewer |
| deliver-feature, tdd | implement |
| review-change | review |
| orchestrate | orchestrate |

Use the new test skill for exploratory trials. On Codex, invoke tester and reviewer through the read-only launcher. Remove obsolete command examples and never keep writable aliases for restricted roles.

6. Stage and review the entire upgrade. Run the [project checks](#update-a-checkout), including offline verification. From the template run `python -B tools/agent_config/sync.py --check ../project`. A second preview should show no differences. Restart clients and check discovery and restrictions before publishing.
7. Keep the upgrade in one commit. To roll back, revert that commit as a unit and verify the restored release. If interrupted before committing, inspect the diff and recover the original snapshot on the isolated branch before retrying. Never discard unrelated edits.

## Change the skill prefix

Keep the existing slug unless you deliberately want to rename the commands. For a fresh project using the default slug, first confirm that the new paths are free. The example uses Git Bash.

```sh
git mv .agents/plugins/project .agents/plugins/inventory
for client in .agents .claude; do
  for skill in implement orchestrate review test; do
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

Preview lists proposed changes. An update needs a valid release lock and its matching installed snapshot. Copying a lock into a new project cannot authorize overwriting local files. If verification fails, reconcile the original installation before updating. For a [2.x upgrade](#upgrade-from-2x), use the explicit migration procedure.

Apply updates the managed tools, rendered clients, common instructions and lock. Check reports differences without writing. Review, test and commit each project's update separately. The lock records the source, version, full commit and SHA-256 digest. The template's distribution script stays in the private repository.

Generation and sync replace files individually. Sync writes the lock last. After an interruption, inspect the reported projects and preview the same release again. Retry the incomplete and pending projects. If sync reports a local edit, reconcile it manually before retrying. Completed files can remain in place. Check each resulting project with the [local and CI checks](#update-a-checkout).

To check an older project, use its locked commit in a separate clean template checkout. To roll back, revert the project's update commit or apply the previous release, then repeat both sets of checks. Review obsolete files and role migrations separately.
