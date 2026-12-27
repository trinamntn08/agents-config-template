# Maintain the shared configuration

Use Python 3.11+ from the repository root. The generated files are committed alongside their sources. No sibling repository or network access is needed for generation.

| To change | Edit |
| --- | --- |
| Role descriptions and instructions | [roles.toml](roles.toml) |
| Role table and common rules in the root guide | [roles.md](roles.md) |
| Skill text and descriptions | [skills/](skills/) |
| Client tool lists and output formats | [generate.py](generate.py) |
| Workflow, handoff, client imports or Codex settings | The corresponding template in [files/](files/) |
| Role checks, launcher, command guard or tests | The scripts in [tools/](../) |
| Local build, testing, paths, compatibility or Git rules | [AGENTS.md](../../AGENTS.md) outside the marked section and [project.md](../../docs/agents/project.md) |
| Display name, skill prefix, heading anchors and credential exclusions | [project.toml](../../docs/agents/project.toml) |
| Client permissions and plugin metadata | [.claude/settings.json](../../.claude/settings.json) and the plugin manifest in [.agents/plugins/](../../.agents/plugins/) |

The renderer substitutes `{{project}}`, `{{slug}}`, `{{checks}}` and `{{git}}` from the target profile. It replaces only the section between the two shared-agents markers in AGENTS.md. Keep those markers on separate lines. Each skill is written in full to both client skill directories.

## Update a checkout

```sh
python tools/agent_config/generate.py
python tools/agent_config/generate.py --check
python tools/check_agents.py
python -B -m unittest discover -s tools -p 'test_*.py'
git diff --check
```

The first command lists and writes changed files. The second reports drift without repairing it. The generator never removes stale files. Inspect unexpected roles before continuing. In particular, keep the three [restricted Codex profiles](../../.codex/read-only/) outside the writable agent directory. Stage new documentation before relying on link checks. Verify the [read-only assignments](../../docs/agents/workflow.md#read-only-assignments) in the actual clients.

## Adopt in an existing repository

Work on a clean branch. Review a diff against the template before copying anything. The generator expects an initialized profile and guide. It can replace generated files in the target.

1. Merge the root instructions, retaining the target's local rules, one shared marker pair and the headings referenced by the profile. Bring over the [project files](../../docs/agents/), client setup guides, [source credits](../../docs/provenance.md) and [notice](../../docs/notices/smartsmash.txt).
2. Bring over the generator sources, Python scripts and tests in [tools/](../). Merge the template's ignore rules, Claude settings, plugin manifest and CI job with the target's equivalents. Preserve private overrides and review permissions before running code.
3. Compare existing roles, skills and client instruction files with the template first. The checker expects exactly six project roles and four skills in the managed directories. Resolve conflicts deliberately. Preserve useful custom instructions in the project guides or extend the generator, checks and tests together.
4. Customize the profile, [regenerate and check](#update-a-checkout) in the target. Review the complete diff, including new files. Confirm that existing build and test workflows still work.

## Change the skill prefix

This is optional. Keeping `project` gives the same command names across repositories. To switch a fresh copy to `inventory`, start with a clean checkout and confirm the new paths are free. Move the plugin and all eight skill directories in Git. These examples use a POSIX shell such as Git Bash.

```sh
git mv .agents/plugins/project .agents/plugins/inventory
for client in .agents .claude; do
  for skill in deliver-feature orchestrate review-change tdd; do
    git mv "$client/skills/project-$skill" "$client/skills/inventory-$skill"
  done
done
```

Set `slug = "inventory"` in the profile and `"name": "inventory"` in the moved plugin manifest. Update the plugin links and skill examples in the root README and client setup guides. Run the [update commands](#update-a-checkout). Inspect both staged and unstaged changes. Check for any remaining old directories, then stage the regenerated files with the renames.

## Compare several projects

For initialized projects using the same standard, pass explicit paths to check the outputs against one reviewed source revision.

```sh
python tools/agent_config/generate.py --check . ../another-project
```

Omit `--check` only when ready to update the listed targets. That operation writes the rendered files and shared checker, launcher, guard and their tests. It leaves each project's generator sources, profile, client policies and plugin manifest in place. To adopt a new version permanently, merge the reviewed source changes as well, then run each project's own checks. The command performs no Git operations.
