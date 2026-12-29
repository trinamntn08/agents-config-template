"""Test disposable configurations."""

import io
from pathlib import Path
import shutil
import subprocess
import tempfile
import tomllib
import unittest
from unittest.mock import patch

import check_agents
from check_agents import SLUG


class GitProtectionTests(unittest.TestCase):
    """Run the checker with a real, disposable index and synthetic path names."""

    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.git("init", "-q")
        # Keep project-specific install requirements out of these fixtures.
        self.profile = self.root / "docs/agents/project.toml"
        self.profile.parent.mkdir(parents=True)
        self.profile.write_text('slug = "demo"\ngit_protection = true\n', encoding="utf-8")
        self.lock = self.profile.with_name("template.lock.toml")
        self.ignore = self.root / ".gitignore"
        self.rules = (".env\n.env.*\n!.env.example\n*.pem\n*.key\nsecrets/\nCLAUDE.local.md\n"
                      ".claude/settings.local.json\n.gemini/settings.local.json\n"
                      ".codex/config.local.toml\n.codex/auth.json\n")
        self.ignore.write_text(self.rules, encoding="utf-8")
        self.enterContext(patch.object(check_agents, "ROOT", self.root))
        for check in ("check_config", "check_roles", "check_skills", "check_links", "check_instruction_paths"):
            self.enterContext(patch.object(check_agents, check))

    def git(self, *args):
        return subprocess.run(["git", "-C", self.root, "-c", "user.name=Fixture",
                               "-c", "user.email=fixture@example.invalid", "-c", "commit.gpgsign=false",
                               *args], capture_output=True, check=True).stdout

    def check(self, code):
        with patch("sys.stdout", new_callable=io.StringIO), patch("sys.stderr", new_callable=io.StringIO) as errors:
            self.assertEqual(check_agents.main(), code, errors.getvalue())
            return errors.getvalue()

    def test_require_project_rules_even_with_personal_exclusions(self):
        self.check(0)
        (self.root / ".git/info/exclude").write_text(self.rules, encoding="utf-8")
        self.ignore.write_text("/.env\n", encoding="utf-8")
        self.assertIn("nested/.env", self.check(1))
        self.ignore.write_text(self.rules + "!.codex/auth.json\n", encoding="utf-8")
        self.assertIn(".codex/auth.json", self.check(1))

    def test_one_release_grace_period_only_for_existing_profiles(self):
        self.ignore.unlink()
        self.lock.write_text('version = "2.0.0"\n', encoding="utf-8")
        self.assertIn("missing Git exclusions", self.check(1))
        self.profile.write_text('slug = "demo"\n', encoding="utf-8")
        self.assertIn("warning", self.check(0).lower())
        self.lock.write_text('version = "2.0.1"\n', encoding="utf-8")
        self.assertIn("missing Git exclusions", self.check(1))
        self.lock.unlink()
        self.assertIn("missing Git exclusions", self.check(1))

    def test_staged_and_committed_files_always_fail_without_modification(self):
        self.profile.write_text('slug = "demo"\n', encoding="utf-8")
        self.lock.write_text('version = "2.0.0"\n', encoding="utf-8")
        for name in (".env", "nested/service.key", ".codex/auth.json", "docs/secrets/password.txt"):
            path = self.root / name
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(b"synthetic-content")
            self.git("add", "-f", name)
        for committed in (False, True):
            if committed:
                self.git("commit", "-qm", "Fixture")
            for rules in ("", self.rules):
                with self.subTest(committed=committed, rules=bool(rules)):
                    self.ignore.write_text(rules, encoding="utf-8")
                    before = self.git("ls-files", "-s")
                    error = self.check(1)
                    for name in (".env", "nested/service.key", ".codex/auth.json", "docs/secrets/password.txt"):
                        self.assertIn(name, error)
                        self.assertEqual((self.root / name).read_bytes(), b"synthetic-content")
                    self.assertNotIn("synthetic-content", error)
                    self.assertEqual(self.git("ls-files", "-s"), before)

    def test_exceptions_are_exact_and_relative(self):
        for name in (".env.example", "public.key"):
            (self.root / name).touch()
            self.git("add", "-f", name)
        self.profile.write_text('git_exceptions = ["public.key"]\n', encoding="utf-8")
        self.check(0)
        for value in ("*.key", "../public.key", "/public.key", "C:/public.key", "secrets/"):
            self.profile.write_text(f'git_exceptions = ["{value}"]\n', encoding="utf-8")
            self.assertIn("git_exceptions", self.check(1))

    def test_tracked_names_ignore_case_but_exceptions_are_literal(self):
        self.profile.write_text('git_exceptions = ["public.key"]\n', encoding="utf-8")
        names = (".codex/AUTH.JSON", "Public.KEY", "doc/Secrets/test", ".ENV.EXAMPLE", "claude.LOCAL.md")
        for name in names:
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
            self.git("add", "-f", name)
        error = self.check(1)
        for name in names:
            self.assertIn(name, error)


class AgentChecks(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for pattern in ("docs/agents/project.md", "docs/agents/project.toml",
                        "AGENTS.md", "CLAUDE.md", ".codex/config.toml",
                        ".claude/settings.json", ".agents/plugins/*/plugin.json",
                        ".codex/agents/*.toml", ".codex/read-only/*.toml", ".agents/plugins/*/agents/*.md",
                        ".claude/agents/*.md",
                        ".agents/skills/*/SKILL.md", ".claude/skills/*/SKILL.md"):
            for source in check_agents.ROOT.glob(pattern):
                copy = self.root / source.relative_to(check_agents.ROOT)
                copy.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, copy)
        self.enterContext(patch.object(check_agents, "ROOT", self.root))

    def replace(self, filename, before, after):
        path = self.root / filename
        text = path.read_text(encoding="utf-8")
        self.assertIn(before, text)
        path.write_text(text.replace(before, after), encoding="utf-8")

    def swap_destinations(self, first, second):
        self.replace("AGENTS.md", first, "placeholder")
        self.replace("AGENTS.md", second, first)
        self.replace("AGENTS.md", "placeholder", second)

    def move_to_example(self, filename, reference, replacement):
        self.replace(filename, reference, replacement)
        with (self.root / filename).open("a", encoding="utf-8") as file:
            file.write(f"\n```markdown\n{reference}\n```\n")

    def test_shared_setup(self):
        check_agents.check_config()
        check_agents.check_roles()
        check_agents.check_skills()

    def test_credential_protection(self):
        settings = self.root / ".claude/settings.json"
        original = settings.read_text(encoding="utf-8")
        profile = self.root / "docs/agents/project.toml"
        for rule in tomllib.loads(profile.read_text(encoding="utf-8"))["required_read_denials"]:
            with self.subTest(rule=rule):
                settings.write_text(original.replace(rule, "Read(unrelated)"), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "Claude settings"):
                    check_agents.check_config()

    def test_shared_settings_cannot_disable_the_command_guard(self):
        self.replace(".claude/settings.json", '"permissions"', '"disableAllHooks": true, "permissions"')
        with self.assertRaisesRegex(ValueError, "disableAllHooks"):
            check_agents.check_config()

    def test_missing_project_instructions(self):
        self.replace("docs/agents/project.md", "## domain-tester", "## other")
        with self.assertRaisesRegex(ValueError, "domain-tester"):
            check_agents.check_config()

    def test_unknown_project_anchor(self):
        self.replace("docs/agents/project.toml", 'checks = "', 'checks = "absent-')
        with self.assertRaisesRegex(ValueError, "anchor"):
            check_agents.check_config()

    def test_links_skip_private_files_and_other_worktrees(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(check_agents, "ROOT", Path(folder).resolve()):
            profile = Path(folder) / "docs/agents/project.toml"
            profile.parent.mkdir(parents=True)
            profile.write_text('local_paths = ["CLAUDE.local.md", "docs/private/"]', encoding="utf-8")
            for name in ("CLAUDE.local.md", ".claude/worktrees/other/README.md", "docs/private/notes.md"):
                path = Path(folder) / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("[local](missing.md)", encoding="utf-8")
            guide = Path(folder) / "AGENTS.md"
            guide.write_text("[guide](AGENTS.md)", encoding="utf-8")
            self.assertEqual(check_agents.check_links(), 1)
            guide.write_text("[guide](missing.md)", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "missing link target"):
                check_agents.check_links()

    def test_links_skip_untracked_notes(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(check_agents, "ROOT", Path(folder).resolve()):
            def git(*args):
                subprocess.run(["git", "-C", folder, *args], check=True, capture_output=True)

            profile = Path(folder) / "docs/agents/project.toml"
            profile.parent.mkdir(parents=True)
            profile.write_text("local_paths = []", encoding="utf-8")
            (Path(folder) / "AGENTS.md").write_text("[guide](AGENTS.md)", encoding="utf-8")
            for name in ("draft.md", "docs/agents/draft caf\u00e9.md"):
                with self.subTest(name=name):
                    note = Path(folder) / name
                    note.write_text("[old](missing.md)", encoding="utf-8")
                    # Without Git there is no way to tell notes apart, so check everything.
                    with self.assertRaisesRegex(ValueError, "missing link target"):
                        check_agents.check_links()
                    git("init")
                    git("add", "AGENTS.md")
                    self.assertEqual(check_agents.check_links(), 1)
                    git("add", name)
                    with self.assertRaisesRegex(ValueError, "missing link target"):
                        check_agents.check_links()
                    note.unlink()
                    (Path(folder) / ".git").rename(Path(folder) / f"old-{note.stem}")

    def test_setup_note_paths_checked_only_after_staging(self):
        # Keep both document checks active without copying the sources the real guides refer to.
        for check in ("check_config", "check_roles", "check_skills"):
            self.enterContext(patch.object(check_agents, check))
        subprocess.run(["git", "init", "-q", self.root], check=True)
        (self.root / ".gitignore").write_text("*\n!docs/\n!docs/*\n", encoding="utf-8")
        name = "docs/draft-setup.md"
        note = self.root / name
        note.write_text("See `missing.py`.", encoding="utf-8")
        read = check_agents.markdown_without_examples
        self.enterContext(patch.object(check_agents, "markdown_without_examples",
                                       side_effect=lambda path: read(path) if path == note else ""))
        with patch("sys.stdout", new_callable=io.StringIO) as output, \
                patch("sys.stderr", new_callable=io.StringIO) as errors:
            self.assertEqual(check_agents.main(), 0, errors.getvalue())
            self.assertIn(name, output.getvalue())
            subprocess.run(["git", "-C", self.root, "add", name], check=True)
            self.assertEqual(check_agents.main(), 1)
            self.assertIn("missing instruction path: missing.py", errors.getvalue())

    def test_missing_role(self):
        (self.root / ".codex/agents/test-developer.toml").unlink()
        with self.assertRaisesRegex(ValueError, "Codex.*test-developer"):
            check_agents.check_roles()

    def test_swapped_role_destinations(self):
        self.swap_destinations("ui-developer.toml", "core-developer.toml")
        with self.assertRaisesRegex(ValueError, "AGENTS.md.*developer"):
            check_agents.check_roles()

    def test_swapped_skill_destinations(self):
        self.swap_destinations(f"{SLUG}-review-change/SKILL.md",
                               f"{SLUG}-deliver-feature/SKILL.md")
        with self.assertRaisesRegex(ValueError, "AGENTS.md.*(review-change|deliver-feature)"):
            check_agents.check_skills()

    def test_custom_skill_can_link_to_shared_workflow_and_review(self):
        local = self.root / ".agents/skills" / f"team-{SLUG}-tdd/SKILL.md"
        local.parent.mkdir()
        local.write_text(f"---\nname: {local.parent.name}\n---\n"
                         "[workflow](../../../docs/agents/workflow.md#choose-the-workflow)\n"
                         f"[review](../{SLUG}-review-change/SKILL.md)", encoding="utf-8")
        check_agents.check_skills()

    def test_local_skill_top_level_name_only(self):
        local = self.root / ".claude/skills" / f"local-{SLUG}/SKILL.md"
        local.parent.mkdir()
        for header in (f"name: >-\n  {SLUG}-tdd", f"'name': |- # command\n  {SLUG}-tdd",
                       f"  name: {SLUG}-tdd\n# comment\n  description: Test",
                       f"# comment\n\n  name: >-\n    {SLUG}-tdd\n# comment\n  description: Test",
                       f"  name: |1-\n   {SLUG}-tdd\n # comment\n  description: Test",
                       f"name: >-\n  {SLUG}-tdd\n # comment\ndescription: foo",
                       f"name: |3-\n   {SLUG}-tdd\n  # comment\ndescription: foo",
                       f"name: >-2\n  {SLUG}-tdd\n # comment",
                       f"name:\n  >-\n    {SLUG}-tdd\n  # comment",
                       f"name:\n  # comment\n  {SLUG}-tdd # alias",
                       f'name: "{SLUG}\\u002dtdd" # alias', f'name:\n  "{SLUG}\\u002dtdd" # alias'):
            with self.subTest(header=header):
                local.write_text(f"---\n{header}\n---\nLocal skill.\n", encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "duplicate"):
                    check_agents.check_skills()
        local.write_text(f'---\nname: local-{SLUG}\nmetadata:\n  name: {SLUG}-tdd\n---\n', encoding="utf-8")
        check_agents.check_skills()
        local.write_text(f"---\n# comment\n  description: |\n    name: {SLUG}-tdd\n"
                         f"  name: local-{SLUG}\n---\n", encoding="utf-8")
        check_agents.check_skills()
        # Inside a literal scalar, an equally indented hash belongs to the value.
        local.write_text(f"---\nname: |2-\n  {SLUG}-tdd\n  # suffix\n---\n", encoding="utf-8")
        check_agents.check_skills()

    def test_local_skill_name_escapes(self):
        skill = self.root / ".agents/skills" / f"local-{SLUG}/SKILL.md"
        skill.parent.mkdir()
        for escape in (r"\x2d", r"\u002d", r"\U0000002D"):
            with self.subTest(escape=escape):
                skill.write_text(f'---\nname: "local{escape}sample"\n---\n', encoding="utf-8")
                check_agents.check_skills()
                skill.write_text(f'---\nname: "{SLUG}{escape}tdd"\n---\n', encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "duplicate"):
                    check_agents.check_skills()
        for value in (r'"invalid\xzz"', r'"invalid\UFFFFFFFF"', '"unclosed', "*alias", "!!str team", ""):
            with self.subTest(value=value):
                skill.write_text(f"---\nname: {value}\n---\n", encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "SKILL.md.*use a simple name"):
                    check_agents.check_skills()

    def test_local_skill_rejects_old_generated_commands(self):
        # Excerpts from 1.4.0, kept inline for offline installations.
        examples = {
            "tdd": ("# Test-driven development in Service", "## Assign each feature or fix\n\n"
                    "The primary agent records the base commit, observable acceptance criteria and a test list."),
            "deliver-feature": ("# Deliver a Service change", "1. Identify the outcome, entry point and "
                                "[owner](../../../AGENTS.md#repository-map). For each feature or fix, assign one builder"),
            "orchestrate": ("# Coordinate Service work", "For planning, review or testing alone, stay read-only "
                            "and return the requested plan, findings or evidence. Skip implementation and publication."),
        }
        for command, (title, excerpt) in examples.items():
            with self.subTest(command=command):
                name = f"old-{SLUG}-{command}"
                skill = self.root / f".agents/skills/{name}/SKILL.md"
                skill.parent.mkdir()
                skill.write_text(f'---\nname: "{name}"\n---\n\n{title}\n\n{excerpt}\n', encoding="utf-8")
                try:
                    with self.assertRaisesRegex(ValueError, "stale"):
                        check_agents.check_skills()
                finally:
                    skill.unlink()

    def test_custom_skills_do_not_mask_missing_or_duplicate_managed_skills(self):
        for directory in (".agents/skills", ".claude/skills"):
            local = self.root / directory / f"team-{SLUG}-tdd/SKILL.md"
            local.parent.mkdir()
            local.write_text(f"---\nname: {local.parent.name}\n---\n\nSee [rules](../../../AGENTS.md).",
                             encoding="utf-8")
            check_agents.check_skills()
            for entry in (f"name: {SLUG}-tdd", f"\"name\": '{SLUG}-tdd'", f"'name': \"{SLUG}-tdd\" # alias"):
                local.write_text(f"---\n{entry}\n---\n", encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "duplicate"):
                    check_agents.check_skills()
            local.unlink()
            managed = self.root / directory / f"{SLUG}-tdd/SKILL.md"
            old = self.root / directory / f"old-{SLUG}-tdd/SKILL.md"
            old.parent.mkdir()
            copy = managed.read_text(encoding="utf-8").replace(f"../{SLUG}-", f"../old-{SLUG}-")
            old.write_text(copy.replace(f'name: "{SLUG}-tdd"', f'name: "old-{SLUG}-tdd"'), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "stale"):
                check_agents.check_skills()
            old.unlink()
            original = managed.read_bytes()
            managed.unlink()
            with self.assertRaisesRegex(ValueError, "missing"):
                check_agents.check_skills()
            managed.write_bytes(original)

    def test_claude_skill_differs_from_shared_skill(self):
        for name in sorted(check_agents.SKILLS):
            path = self.root / f".claude/skills/{name}/SKILL.md"
            target = f".agents/skills/{name}/SKILL.md"
            shared = (self.root / target).read_text(encoding="utf-8")
            header = shared.partition("\n---\n")[0]
            for label, changed in (
                    ("extra text", shared + "\nLocal drift.\n"),
                    ("other description", shared.replace('description: "', 'description: "Local. ', 1)),
                    ("link instead of the text", f"{header}\n---\n\nFollow [{target}](../../../{target}).\n")):
                with self.subTest(name=name, change=label):
                    path.write_text(changed, encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, f"claude.*{name}.*differs"):
                        check_agents.check_skills()
            path.write_text(shared, encoding="utf-8")

    def test_orchestration_missing_role(self):
        self.replace(f".agents/skills/{SLUG}-orchestrate/SKILL.md",
                     "`ui-tester`", "`viewport-tester`")
        with self.assertRaisesRegex(ValueError, "orchestrate.*ui-tester"):
            check_agents.check_skills()

    def test_orchestration_missing_tdd_link(self):
        self.replace(f".agents/skills/{SLUG}-orchestrate/SKILL.md",
                     f"[TDD](../{SLUG}-tdd/SKILL.md)", f"(../{SLUG}-tdd/SKILL.md)")
        with self.assertRaisesRegex(ValueError, "orchestrate.*TDD"):
            check_agents.check_skills()

    def test_role_only_in_example(self):
        self.move_to_example(f".agents/skills/{SLUG}-orchestrate/SKILL.md",
                             "`ui-tester`", "`viewport-tester`")
        with self.assertRaisesRegex(ValueError, "orchestrate.*ui-tester"):
            check_agents.check_skills()

    def test_tdd_link_only_in_example(self):
        self.move_to_example(f".agents/skills/{SLUG}-orchestrate/SKILL.md",
                             f"[TDD](../{SLUG}-tdd/SKILL.md)",
                             f"[TDD](../{SLUG}-deliver-feature/SKILL.md)")
        with self.assertRaisesRegex(ValueError, "orchestrate.*TDD"):
            check_agents.check_skills()

    def test_instructions_differ(self):
        with (self.root / ".claude/agents/ui-developer.md").open("a", encoding="utf-8") as file:
            file.write("\nLocal instruction drift.\n")
        with self.assertRaisesRegex(ValueError, "ui-developer.md.*instructions"):
            check_agents.check_roles()

    def test_codex_permissions_override(self):
        with (self.root / ".codex/read-only/change-reviewer.toml").open("a", encoding="utf-8") as file:
            file.write('\nsandbox_mode = "workspace-write"\n')
        with self.assertRaisesRegex(ValueError, "change-reviewer.toml"):
            check_agents.check_roles()

    def test_codex_wrong_instruction_type(self):
        path = self.root / ".codex/agents/ui-developer.toml"
        header = path.read_text(encoding="utf-8").split("developer_instructions =")[0]
        path.write_text(header + "developer_instructions = 7\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "ui-developer.toml.*developer_instructions"):
            check_agents.check_roles()

    def test_codex_readers_are_separate(self):
        for name in check_agents.READ_ONLY_ROLES:
            with self.subTest(role=name):
                self.assertFalse((self.root / f".codex/agents/{name}.toml").exists())
                self.assertTrue((self.root / f".codex/read-only/{name}.toml").is_file())

    def test_codex_duplicate_reader(self):
        for name in check_agents.READ_ONLY_ROLES:
            with self.subTest(role=name):
                alias = self.root / f".codex/agents/{name}.toml"
                shutil.copyfile(self.root / f".codex/read-only/{name}.toml", alias)
                with self.assertRaisesRegex(ValueError, f"Codex.*{name}"):
                    check_agents.check_roles()
                alias.unlink()

    def test_nested_alias(self):
        for folder in (Path(".codex/agents"), *check_agents.CLIENTS.values()):
            with self.subTest(folder=folder):
                source = next((self.root / folder).glob("ui-developer.*"))
                alias = source.parent / "other" / source.name
                alias.parent.mkdir()
                shutil.copyfile(source, alias)
                with self.assertRaisesRegex(ValueError, "other/ui-developer"):
                    check_agents.check_roles()
                alias.unlink()

    def test_previous_plugin_cannot_register_a_second_reader(self):
        plugin = self.root / ".agents/plugins/previous"
        agents = plugin / "agents"
        agents.mkdir(parents=True)
        (plugin / "plugin.json").write_text('{"name":"previous","version":"0.1.0"}', encoding="utf-8")
        definition = ('---\nname: "change-reviewer"\ndescription: "Review"\n'
                      'subagent: true\ntools: ["read_file","run_command"]\n---\n\nReview.\n')
        (agents / "other.md").write_text(definition.replace("change-reviewer", "other"), encoding="utf-8")
        check_agents.check_roles()
        for filename in ("change-reviewer.md", "renamed.md"):
            with self.subTest(filename=filename):
                old = agents / filename
                old.write_text(definition, encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "previous.*" + filename):
                    check_agents.check_roles()
                old.unlink()

    def test_claude_readers_cannot_edit(self):
        for name in check_agents.READ_ONLY_ROLES:
            with self.subTest(name=name):
                self.replace(f".claude/agents/{name}.md", "Read, Glob", "Read, Edit, Glob")
                with self.assertRaisesRegex(ValueError, f"{name}.md.*tools"):
                    check_agents.check_roles()
                self.replace(f".claude/agents/{name}.md", "Read, Edit, Glob", "Read, Glob")

    def test_claude_readers_require_the_command_guard(self):
        for name in check_agents.READ_ONLY_ROLES:
            path = self.root / f".claude/agents/{name}.md"
            original = path.read_text(encoding="utf-8")
            unguarded = "".join(line for line in original.splitlines(keepends=True) if not line.startswith("hooks:"))
            for label, changed in (("no hook", unguarded),
                                   ("ignored failure", original.replace(" || exit 2", "")),
                                   ("wrong event", original.replace("PreToolUse", "PostToolUse")),
                                   ("wrong script", original.replace("review_git.py", "other.py"))):
                with self.subTest(name=name, change=label):
                    self.assertNotEqual(changed, original)
                    path.write_text(changed, encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, f"{name}.md.*guard"):
                        check_agents.check_roles()
            path.write_text(original, encoding="utf-8")

    def test_no_extra_reader_metadata(self):
        for directory in check_agents.CLIENTS.values():
            path = directory / "change-reviewer.md"
            original = (self.root / path).read_bytes()
            with self.subTest(directory=directory):
                self.replace(path, "tools:", 'mcpServers: ["extra"]\ntools:')
                with self.assertRaisesRegex(ValueError, "change-reviewer.md.*metadata"):
                    check_agents.check_roles()
            (self.root / path).write_bytes(original)

    def test_no_implicit_antigravity_tools(self):
        self.replace(f".agents/plugins/{SLUG}/agents/domain-tester.md",
                     "excludeDefaultComponents: true", "excludeDefaultComponents: false")
        with self.assertRaisesRegex(ValueError, "domain-tester.md.*default"):
            check_agents.check_roles()

    def test_domain_tester_rejects_write_tool(self):
        self.replace(f".agents/plugins/{SLUG}/agents/domain-tester.md", '"read_file"', '"read_file","write_file"')
        with self.assertRaisesRegex(ValueError, "domain-tester.md.*tools"):
            check_agents.check_roles()

    def test_ui_tester_rejects_edit_tool(self):
        self.replace(f".agents/plugins/{SLUG}/agents/ui-tester.md",
                     '"read_file"', '"read_file","edit_file"')
        with self.assertRaisesRegex(ValueError, "ui-tester.md.*tools"):
            check_agents.check_roles()


if __name__ == "__main__":
    unittest.main()
