"""Exercise release synchronization using disposable Git repositories."""

import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest

if __package__:
    from .agent_config import generate
else:
    from agent_config import generate


LOCK = "docs/agents/template.lock.toml"
CONFIG = "tools/agent_config"
PROFILE = "docs/agents/project.toml"


def git(root, *args):
    return subprocess.run(
        ["git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
         "-c", "commit.gpgsign=false", "-c", "core.autocrlf=false", *args],
        cwd=root, capture_output=True, check=True, encoding="utf-8").stdout.strip()


def commit(root):
    git(root, "add", "-f", ".")
    git(root, "commit", "-qm", "Fixture")


def contents(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*")
            if ".git" not in p.parts and p.is_file()}


class SyncTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = Path(cls.enterClassContext(tempfile.TemporaryDirectory()))
        cls.template = base / "template"
        shutil.copytree(Path(__file__).parent, cls.template / "tools",
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        (cls.template / "tools/private.py").write_text("private", encoding="utf-8")
        git(cls.template, "init", "-q")
        commit(cls.template)
        cls.revision = git(cls.template, "rev-parse", "HEAD")
        cls.fixture = base / "consumer"
        (cls.fixture / "docs/agents").mkdir(parents=True)
        (cls.fixture / PROFILE).write_bytes(
            b'project = "Service"\nslug = "service"\nchecks = "commands"\ngit = "policy"\ngit_protection = true\n')
        (cls.fixture / "AGENTS.md").write_bytes(
            b"Local instructions\r\n<!-- shared-agents:start -->\r\nOld\r\n"
            b"<!-- shared-agents:end -->\r\nLocal policy.")
        (cls.fixture / "docs/agents/project.md").write_bytes(b"Local examples.")
        (cls.fixture / ".claude").mkdir()
        (cls.fixture / ".claude/settings.json").write_bytes(b'{"permissions":{}}')
        git(cls.fixture, "init", "-q")
        commit(cls.fixture)

    def setUp(self):
        # The tools report resolved paths. A temporary folder can have a short Windows name.
        base = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.source = base / "source"
        self.first = base / "first"
        self.second = base / "second"
        shutil.copytree(self.template, self.source)
        shutil.copytree(self.fixture, self.first)

    def copy_second_project(self):
        shutil.copytree(self.fixture, self.second)

    def cli(self, script, *args, success=True):
        result = subprocess.run([sys.executable, script, *args], cwd=self.first, capture_output=True,
                                encoding="utf-8", errors="replace")
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode == 0, success, output)
        self.assertNotIn("Traceback", output)  # A crash is not a refusal.
        return output

    def sync(self, *args, success=True):
        return self.cli(self.source / CONFIG / "sync.py", *args, success=success)

    def set_version(self, version):
        path = self.source / CONFIG / "VERSION"
        if path.read_text().strip() != version:
            path.write_bytes(f"{version}\n".encode())
            commit(self.source)

    def test_stable_template_metadata(self):
        version = (Path(__file__).parent / "agent_config/VERSION").read_text().strip()
        plugin = Path(__file__).parents[1] / ".agents/plugins/project/plugin.json"
        self.assertRegex(version, r"^(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)$")
        self.assertFalse(version.startswith("0.0."))
        self.assertEqual(json.loads(plugin.read_text(encoding="utf-8"))["version"], version)

    def test_wip_rename_and_stable_upgrade(self):
        for version in ("3.0.0", "0.0.1", "0.0.2", "0.1.0"):
            self.set_version(version)
            self.sync("--apply", self.first)
            commit(self.first)
            self.sync("--check", self.first)
            self.cli(self.first / CONFIG / "verify.py")
            self.assertEqual(tomllib.loads((self.first / LOCK).read_text())["version"], version)

    def legacy_project(self):
        # Pin the v2 inventory independently of the current generator.
        self.set_version("0.0.1")
        names = []
        definitions = []
        for role in ("ui-developer", "core-developer", "test-developer",
                     "ui-tester", "domain-tester", "change-reviewer"):
            definitions.append(f'[{role}]\ndescription = "Use {{{{project}}}}"\ninstructions = "Read guidance."\n')
            # State the 2.0.0 permissions here so the migration check is compared with an independent copy.
            writer = role.endswith("-developer")
            antigravity = dict(subagent=True, mainAgent=False)
            if writer:
                web = role != "test-developer"
                claude = dict(tools="Read, Edit, Write, Bash, Glob, Grep" + ", WebFetch, WebSearch" * web)
                antigravity["tools"] = (["read_file", "edit_file", "write_file", "run_command"]
                                        + ["manage_task", "search_web"] * web)
            else:
                claude = dict(tools="Read, Glob, Grep, Bash", hooks=generate.COMMAND_GUARD)
                antigravity.update(excludeDefaultComponents=True, tools=[
                    "read_file", "grep_search", "find_by_name", "list_dir", "send_message"])
            for name, value in generate.profile_files(role, "Use Service", "Read guidance.", "service", writer,
                                                      claude, antigravity):
                path = self.first / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(value.encode())
                names.append(name)
        for skill in ("deliver-feature", "review-change", "tdd"):
            names.extend((f"{CONFIG}/skills/{skill}.md", f".agents/skills/service-{skill}/SKILL.md",
                          f".claude/skills/service-{skill}/SKILL.md"))
        local = self.first / ".agents/skills/local/SKILL.md"
        local.parent.mkdir(parents=True)
        local.write_bytes(b"Local skill")
        files = {f"{CONFIG}/{name}": "raise RuntimeError('untrusted')\n" for name in
                 ("README.md", "generate.py", "verify.py")}
        files[f"{CONFIG}/roles.toml"] = "".join(definitions)
        files.update({f"tools/{name}.py": "raise RuntimeError('untrusted')\n" for name in (
            "check_agents", "test_check_agents", "run_read_only", "test_run_read_only", "review_git",
            "test_review_git", "agent_usage", "test_agent_usage", "test_codex_usage", "test_generate_agents")})
        files[f"{CONFIG}/VERSION"] = "2.0.0\n"
        files[f"{CONFIG}/roles.md"] = "Old\n"
        for name in (".clang-format", ".codex/config.toml", "GEMINI.md", "CLAUDE.md",
                     "docs/agents/workflow.md", "docs/agents/handoff_template.md"):
            (self.first / name).write_bytes(b"Project service")
            files[f"{CONFIG}/files/{name}.in"] = "Project {{slug}}"
        for skill in ("orchestrate", "deliver-feature", "review-change", "tdd"):
            files[f"{CONFIG}/skills/{skill}.md"] = f"Skill {skill}"
            for folder in (".agents", ".claude"):
                path = self.first / folder / f"skills/service-{skill}/SKILL.md"
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(f"Skill {skill}".encode())
        for name, value in files.items():
            path = self.first / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(value.encode())
        lock = dict(version="2.0.0", source="trinamntn08/agents-config-template", commit="a" * 40)
        data = json.dumps([lock, files], sort_keys=True, separators=(",", ":"))
        lock["sha256"] = hashlib.sha256(data.encode()).hexdigest()
        (self.first / LOCK).write_bytes("".join(f'{k} = "{v}"\n' for k, v in lock.items()).encode())
        (self.first / "docs/agents/project.md").write_bytes(b"## ui-developer\nUse service-tdd.\n")
        commit(self.first)
        return names

    def extended_release(self):
        """Commit the next minor release with one more shared guide, skill, script and role."""
        generator = self.source / CONFIG / "generate.py"
        head, guard, tail = generator.read_text(encoding="utf-8").partition('\nif __name__ == "__main__":')
        self.assertTrue(guard)
        additions = ('SHARED_FILES.add("docs/agents/security.md")\nSKILLS.add("audit.md")\n'
                     'SHARED_SCRIPTS += ("audit.py",)\nROLES.add("auditor")\n\n')
        generator.write_bytes((head + additions + guard + tail).encode())
        with (self.source / CONFIG / "roles.toml").open("ab") as roles:
            roles.write(b'\n[auditor]\ndescription = "Audit {{project}}."\ninstructions = "Read guidance."\n')
        version = self.source / CONFIG / "VERSION"
        major, minor, patch = version.read_text(encoding="utf-8").split(".")
        version.write_bytes(f"{major}.{minor}.{int(patch) + 1}\n".encode())
        sources = {CONFIG + "/files/docs/agents/security.md.in": b"# Security in {{project}}\n",
                   CONFIG + "/skills/audit.md": b'---\nname: "{{slug}}-audit"\ndescription: "Audit."\n---\n\n# Audit\n',
                   "tools/audit.py": b'"""Audit."""\n'}
        for name, data in sources.items():
            path = self.source / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        commit(self.source)
        # The role adds no source file: roles.toml is already pinned.
        return [*sources, "docs/agents/security.md", ".agents/skills/service-audit/SKILL.md",
                ".claude/skills/service-audit/SKILL.md", ".codex/read-only/auditor.toml",
                ".agents/plugins/service/agents/auditor.md", ".claude/agents/auditor.md"]

    def test_v2_upgrade_requires_explicit_retirement_and_is_reversible(self):
        names = self.legacy_project()
        original = contents(self.first)
        preview = self.sync("--dry-run", self.first)
        for name in ["--migrate-v2", "docs/agents/project.md"] + names:
            self.assertIn(name, preview)
        self.assertIn("--migrate-v2", self.sync("--apply", self.first, success=False))
        self.assertIn("retire", self.sync("--apply", "--migrate-v2", self.first, success=False))
        self.assertEqual(contents(self.first), original)

        git(self.first, "rm", "-q", "--", *names)
        self.assertIn("--migrate-v2", self.sync("--apply", self.first, success=False))
        self.sync("--apply", "--migrate-v2", self.first)
        self.sync("--check", self.first)
        self.cli(self.first / CONFIG / "verify.py")
        self.assertFalse(self.sync("--apply", self.first).strip())
        for name in (PROFILE, ".claude/settings.json", "docs/agents/project.md", ".agents/skills/local/SKILL.md"):
            self.assertEqual((self.first / name).read_bytes(), original[name])
        self.assertTrue((self.first / ".codex/agents/developer.toml").is_file())
        self.assertTrue((self.first / ".agents/skills/service-implement/SKILL.md").is_file())
        commit(self.first)
        git(self.first, "revert", "--no-edit", "HEAD")
        self.assertEqual(contents(self.first), original)

    def test_v2_upgrade_protects_local_paths_and_dirty_files(self):
        names = self.legacy_project()
        profile = self.first / names[0]
        profile.write_bytes(b"local change")
        self.assertIn("local changes", self.sync("--dry-run", self.first, success=False))
        git(self.first, "restore", names[0])
        for name in ("docs/agents/ui.md", ".agents/skills/service-test/SKILL.md",
                     ".claude/agents/developer.md", "tools/agent_config/skills/review.md"):
            path = self.first / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"project-owned")
        commit(self.first)
        git(self.first, "rm", "-q", "--", *names)
        before = contents(self.first)
        for args in (["--dry-run"], ["--apply", "--migrate-v2"]):
            output = self.sync(*args, self.first, success=False)
            self.assertIn("collision", output)
            self.assertIn("docs/agents/ui.md", output)
            self.assertIn(".agents/skills/service-test/SKILL.md", output)
            self.assertIn(".claude/agents/developer.md", output)
            self.assertIn("tools/agent_config/skills/review.md", output)
            self.assertEqual(contents(self.first), before)

    def test_v2_upgrade_refuses_drift_even_if_status_is_clean(self):
        names = self.legacy_project()
        for name in ("tools/check_agents.py", "CLAUDE.md", "docs/agents/workflow.md", "AGENTS.md"):
            with self.subTest(path=name):
                path = self.first / name
                path.write_bytes(path.read_bytes().replace(b"Old", b"Edited") + b"\n")
                commit(self.first)
                revision = git(self.first, "rev-parse", "HEAD")
                self.assertIn("v2", self.sync("--dry-run", self.first, success=False))
                git(self.first, "revert", "--no-edit", revision)
        git(self.first, "update-index", "--skip-worktree", names[0])
        (self.first / names[0]).unlink()
        self.assertIn("skip-worktree", self.sync("--dry-run", self.first, success=False))

    def test_initial_sync_does_not_replace_committed_v3_names(self):
        skill = self.first / ".agents/skills/service-test/SKILL.md"
        skill.parent.mkdir(parents=True)
        skill.write_bytes(b"existing project skill")
        (self.first / "docs/agents/ui.md").write_bytes(b"existing project guide")
        commit(self.first)
        before = contents(self.first)
        for mode in ("--dry-run", "--apply"):
            output = self.sync(mode, self.first, success=False)
            self.assertIn("collision", output)
            self.assertIn("docs/agents/ui.md", output)
            self.assertIn(".agents/skills/service-test/SKILL.md", output)
            self.assertEqual(contents(self.first), before)

    def test_migration_option_is_exclusive_to_v2_pins(self):
        self.assertIn("pinned v2", self.sync("--apply", "--migrate-v2", self.first, success=False))
        self.sync("--apply", self.first)
        self.assertIn("pinned v2", self.sync("--apply", "--migrate-v2", self.first, success=False))

    def test_bad_pins_cannot_bypass_initial_collision_checks(self):
        guide = self.first / "docs/agents/ui.md"
        guide.write_bytes(b"local implementation guidance")
        base = dict(version="0.0.1", source="trinamntn08/agents-config-template",
                    commit="a" * 40, sha256="d" * 64)
        for pin in ({}, {"version": "3.0.0"}, dict(base, version="1.0.0"),
                    dict(base, version="3.bad"), dict(base, version="4.0.0"),
                    dict(base, source="other"), dict(base, commit="bad"), dict(base, sha256="bad")):
            with self.subTest(pin=pin):
                (self.first / LOCK).write_bytes("".join(f'{k} = "{v}"\n' for k, v in pin.items()).encode())
                commit(self.first)
                before = contents(self.first)
                error = "unsupported upgrade" if pin.get("version") in ("1.0.0", "4.0.0") else "invalid release pin"
                self.assertIn(error, self.sync("--apply", self.first, success=False))
                self.assertEqual(contents(self.first), before)
        # A pin of this major must list its files and outputs as sorted, unique, plain relative paths.
        version = f'"{CONFIG}/VERSION"'
        files, outputs = f"files = [{version}]\n", 'outputs = ["AGENTS.md"]\n'
        bad = [lists + outputs for lists in (
            "", "files = []\n", f"files = {version}\n", f"files = [1, {version}]\n",
            f'files = ["../outside", {version}]\n', f"files = [{version}, {version}]\n",
            f'files = [{version}, "{CONFIG}/README.md"]\n')]
        bad += [files + lists for lists in (
            "", "outputs = []\n", 'outputs = "AGENTS.md"\n', 'outputs = [1, "AGENTS.md"]\n',
            'outputs = ["../outside", "AGENTS.md"]\n', 'outputs = ["AGENTS.md", "AGENTS.md"]\n',
            'outputs = ["tools/b.py", "AGENTS.md"]\n')]
        for lists in bad:
            with self.subTest(lists=lists):
                (self.first / LOCK).write_bytes(
                    ("".join(f'{k} = "{v}"\n' for k, v in base.items()) + lists).encode())
                commit(self.first)
                before = contents(self.first)
                self.assertIn("invalid release pin", self.sync("--apply", self.first, success=False))
                self.assertEqual(contents(self.first), before)

    def test_copied_pin_is_not_proof_of_installation(self):
        self.copy_second_project()
        self.sync("--apply", self.first)
        shutil.copyfile(self.first / LOCK, self.second / LOCK)
        (self.second / "docs/agents/ui.md").write_bytes(b"Local UI conventions")
        (self.second / PROFILE).write_bytes((self.second / PROFILE).read_bytes().replace(
            b"git_protection = true\n", b""))
        commit(self.second)
        before = contents(self.second)
        for mode in ("--dry-run", "--check", "--apply"):
            self.assertIn("missing or redirected pinned file", self.sync(mode, self.second, success=False))
            self.assertEqual(contents(self.second), before)

    def test_edited_output_list_is_not_trusted(self):
        self.sync("--apply", self.first)
        lock = self.first / LOCK
        # Sync would replace a listed path without question, or name it for removal.
        lock.write_bytes(lock.read_bytes().removesuffix(b"]\n") + b'  "zzz/local.md",\n]\n')
        self.assertIn("zzz/local.md", tomllib.loads(lock.read_text(encoding="utf-8"))["outputs"])
        commit(self.first)
        before = contents(self.first)
        for mode in ("--dry-run", "--check", "--apply"):
            self.assertIn("installed snapshot differs", self.sync(mode, self.first, success=False))
            self.assertEqual(contents(self.first), before)
        self.assertIn("Shared tooling differs", self.cli(self.first / CONFIG / "verify.py", success=False))

    def test_v2_upgrade_checks_future_additions(self):
        retired = self.legacy_project()
        added = self.extended_release()
        for name in added:
            path = self.first / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"project-owned")
        commit(self.first)
        git(self.first, "rm", "-q", "--", *retired)
        before = contents(self.first)
        for args in (["--dry-run"], ["--apply", "--migrate-v2"]):
            output = self.sync(*args, self.first, success=False)
            self.assertIn("collision", output)
            for name in added:
                self.assertIn(name, output)
            self.assertEqual(contents(self.first), before)

    def test_prefix_change_preserves_committed_skill(self):
        self.sync("--apply", self.first)
        commit(self.first)
        # A valid pin still permits the installed generator to repair drift.
        original = contents(self.first)
        (self.first / ".claude/skills/service-review/SKILL.md").write_bytes(b"drift")
        self.cli(self.first / CONFIG / "generate.py")
        self.assertEqual(contents(self.first), original)
        skill = self.first / ".claude/skills/renamed-review/SKILL.md"
        skill.parent.mkdir(parents=True)
        skill.write_bytes(b"local skill")
        profile = self.first / PROFILE
        profile.write_bytes(profile.read_bytes().replace(b'slug = "service"', b'slug = "renamed"'))
        git(self.first, "rm", "-qr", ".agents/plugins/service", ".agents/skills", ".claude/skills")
        commit(self.first)
        before = contents(self.first)
        for mode in ("--dry-run", "--check", "--apply"):
            self.assertIn("collision", self.sync(mode, self.first, success=False))
            self.assertEqual(contents(self.first), before)
        self.assertIn("sync", self.cli(self.first / CONFIG / "generate.py", success=False))
        self.assertEqual(contents(self.first), before)
        # A manual edit to the lock must not authorize the renamed outputs.
        lock = self.first / LOCK
        lock.write_bytes(lock.read_bytes().replace(b"service-", b"renamed-").replace(b"/service/", b"/renamed/"))
        before = contents(self.first)
        self.assertIn("sync", self.cli(self.first / CONFIG / "generate.py", success=False))
        self.assertEqual(contents(self.first), before)

    def test_hidden_retired_skill_blocks_prefix_change(self):
        self.sync("--apply", self.first)
        commit(self.first)
        profile = self.first / PROFILE
        profile.write_bytes(profile.read_bytes().replace(b'slug = "service"', b'slug = "renamed"'))
        preview = self.sync("--dry-run", self.first)
        retired = [line for line in preview.splitlines() if line.startswith((".agents/", ".claude/"))]
        hidden = retired.pop()
        git(self.first, "rm", "-q", "--", *retired)
        git(self.first, "update-index", "--skip-worktree", hidden)
        (self.first / hidden).unlink()
        before = contents(self.first)
        for mode in ("--dry-run", "--check", "--apply"):
            error = self.sync(mode, self.first, success=False)
            self.assertIn("skip-worktree", error)
            self.assertIn(hidden, error)
            self.assertEqual(contents(self.first), before)

    def test_hidden_profile_cannot_change_release_paths(self):
        self.sync("--apply", self.first)
        commit(self.first)
        git(self.first, "update-index", "--assume-unchanged", PROFILE)
        profile = self.first / PROFILE
        profile.write_bytes(profile.read_bytes().replace(b'slug = "service"', b'slug = "renamed"'))
        before = contents(self.first)
        for mode in ("--dry-run", "--check", "--apply"):
            error = self.sync(mode, self.first, success=False)
            self.assertIn("assume-unchanged", error)
            self.assertIn(PROFILE, error)
            self.assertEqual(contents(self.first), before)

    def test_preview_v3_lock_has_recovery_instructions(self):
        self.set_version("3.0.0")
        self.sync("--apply", self.first)
        lock = self.first / LOCK
        pin = tomllib.loads(lock.read_text(encoding="utf-8"))
        self.set_version("0.0.1")
        files = {name: (self.first / name).read_text(encoding="utf-8") for name in pin.pop("files")}
        pin.pop("outputs")
        del pin["sha256"]
        data = json.dumps([pin, files], sort_keys=True, separators=(",", ":"))
        pin["sha256"] = hashlib.sha256(data.encode()).hexdigest()
        lock.write_bytes("".join(f'{k} = "{v}"\n' for k, v in pin.items()).encode())
        commit(self.first)
        before = contents(self.first)
        self.assertIn("3.0.0 preview", self.sync("--apply", self.first, success=False))
        self.assertEqual(contents(self.first), before)

    def test_project_can_change_its_skill_prefix_and_keep_updating(self):
        self.sync("--apply", self.first)
        commit(self.first)
        # Change the prefix, preview and retire only the previously managed paths.
        profile = self.first / PROFILE
        profile.write_bytes(profile.read_bytes().replace(b'slug = "service"', b'slug = "renamed"'))
        preview = self.sync("--dry-run", self.first)
        retired = [line for line in preview.splitlines() if line.startswith((".agents/", ".claude/"))]
        expected = [f"{folder}/skills/service-{skill}/SKILL.md"
                    for folder in (".agents", ".claude")
                    for skill in ("explain", "implement", "orchestrate", "review", "test")]
        expected.extend(f".agents/plugins/service/agents/{role}.md"
                        for role in ("developer", "tester", "reviewer"))
        self.assertCountEqual(retired, expected)
        git(self.first, "rm", "-q", "--", *retired)
        self.sync("--apply", self.first)
        commit(self.first)
        self.cli(self.first / CONFIG / "verify.py")
        self.sync("--check", self.first)
        for folder in (".agents", ".claude"):
            skill = self.first / folder / "skills/renamed-explain/SKILL.md"
            self.assertIn(b'name: "renamed-explain"', skill.read_bytes())
        # The next release changes a file whose path carries the prefix.
        version = self.source / CONFIG / "VERSION"
        major, minor, patch = version.read_text(encoding="utf-8").split(".")
        version.write_bytes(f"{major}.{minor}.{int(patch) + 1}\n".encode())
        with (self.source / CONFIG / "skills/implement.md").open("ab") as out:
            out.write(b"\nOne more step.\n")
        commit(self.source)
        self.sync("--apply", self.first)
        self.assertIn(b"One more step.", (self.first / ".claude/skills/renamed-implement/SKILL.md").read_bytes())
        self.assertFalse((self.first / ".claude/skills/service-implement").exists())
        self.sync("--check", self.first)
        self.cli(self.first / CONFIG / "verify.py")

    def test_same_major_upgrade_checks_committed_snapshot_and_allows_retry(self):
        self.sync("--apply", self.first)
        commit(self.first)
        path = self.first / CONFIG / "roles.md"
        path.write_bytes(b"Overridden managed file")
        commit(self.first)
        revision = git(self.first, "rev-parse", "HEAD")
        self.assertIn("installed snapshot differs", self.sync("--apply", self.first, success=False))
        self.assertEqual(path.read_bytes(), b"Overridden managed file")
        git(self.first, "revert", "--no-edit", revision)
        # A previous attempt already installed the new source but left the old lock.
        source = self.source / CONFIG / "roles.md"
        source.write_bytes(source.read_bytes() + b"\nMore rules.\n")
        commit(self.source)
        shutil.copyfile(source, path)
        self.sync("--apply", self.first)
        self.sync("--check", self.first)
        self.assertFalse(self.sync("--apply", self.first).strip())

    def test_same_major_upgrade_and_rollback_follow_the_pinned_paths(self):
        self.sync("--apply", self.first)
        commit(self.first)
        original = contents(self.first)
        added = self.extended_release()
        preview = self.sync("--dry-run", self.first)
        check = self.sync("--check", self.first, success=False)
        for name in added:
            self.assertIn(str(Path(name)), preview)
            self.assertIn(str(Path(name)), check)
        self.assertEqual(contents(self.first), original)
        # A previous attempt may already have written one of the new files.
        shutil.copyfile(self.source / "tools/audit.py", self.first / "tools/audit.py")
        self.sync("--apply", self.first)
        self.sync("--check", self.first)
        self.cli(self.first / CONFIG / "verify.py")
        upgraded = contents(self.first)
        self.assertEqual(set(upgraded) - set(original), set(added))
        pin = tomllib.loads(upgraded[LOCK].decode())
        self.assertLess(set(added[:3]), set(pin["files"]))
        recorded = set(added[3:])
        self.assertLess({*recorded, "tools/audit.py"}, set(pin["outputs"]))
        commit(self.first)
        # The earlier release retires those paths. Sync names them and writes nothing while one remains.
        git(self.source, "checkout", "-q", self.revision)
        preview = self.sync("--dry-run", self.first)
        for name in added:
            self.assertIn(name, preview)
        for mode in ("--check", "--apply"):
            self.assertIn("retires", self.sync(mode, self.first, success=False))
            self.assertEqual(contents(self.first), upgraded)
        # Staged and unstaged removals both count. HEAD still proves the pinned release.
        git(self.first, "rm", "-q", *added[:5])
        for name in added[5:]:
            (self.first / name).unlink()
        # A removal committed before the update leaves no proof. The refusal says what HEAD must hold.
        git(self.first, "commit", "-qm", "Early removal")
        for mode in ("--dry-run", "--check", "--apply"):
            self.assertIn("HEAD must hold the complete pinned release", self.sync(mode, self.first, success=False))
        git(self.first, "reset", "-q", "--soft", "HEAD~1")
        self.sync("--apply", self.first)
        self.assertEqual(contents(self.first), original)
        self.sync("--check", self.first)
        self.cli(self.first / CONFIG / "verify.py")

    def test_same_major_upgrade_does_not_replace_local_files_at_added_paths(self):
        self.sync("--apply", self.first)
        added = self.extended_release()
        for name in added:
            path = self.first / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"project-owned")
        commit(self.first)
        before = contents(self.first)
        for mode in ("--dry-run", "--check", "--apply"):
            output = self.sync(mode, self.first, success=False)
            self.assertIn("collision", output)
            for name in added:
                self.assertIn(name, output)
            self.assertEqual(contents(self.first), before)

    def test_staged_retirement_cannot_hide_committed_profile_edits(self):
        names = self.legacy_project()
        for name in (".codex/agents/ui-developer.toml", ".claude/agents/test-developer.md",
                     ".agents/plugins/service/agents/change-reviewer.md"):
            with self.subTest(name=name):
                path = self.first / name
                path.write_bytes(path.read_bytes() + b"\nLocal edits")
                commit(self.first)
                revision = git(self.first, "rev-parse", "HEAD")
                git(self.first, "rm", "-q", "--", *names)
                before = contents(self.first)
                self.assertIn(name, self.sync("--apply", "--migrate-v2", self.first, success=False))
                self.assertEqual(contents(self.first), before)
                git(self.first, "restore", "--staged", "--worktree", "--", *names)
                git(self.first, "revert", "--no-edit", revision)

    def test_require_protection_for_adoption_but_allow_legacy_upgrades(self):
        self.copy_second_project()
        self.sync("--apply", self.first)
        for root in (self.first, self.second):
            profile = root / PROFILE
            profile.write_bytes(profile.read_bytes().replace(b"git_protection = true\n", b""))
            commit(root)
        before = contents(self.second)
        self.assertIn("git_protection", self.sync("--apply", self.second, success=False))
        self.assertEqual(contents(self.second), before)
        self.set_version("0.0.2")
        self.sync("--apply", self.first)
        self.sync("--check", self.first)
        self.assertEqual((self.first / PROFILE).read_bytes(), before[PROFILE])

    def test_interrupted_sync_reports_partial_project_and_retries_safely(self):
        # Stop just before the second project's third file, after the first project completed.
        self.copy_second_project()
        interrupt = """
import runpy, sys
from pathlib import Path
sys.argv.pop(0)
sys.path.insert(0, str(Path(sys.argv[0]).parent))
original_open = Path.open
def fail(path, mode="r", *args, **kwargs):
    if path.parent == Path(sys.argv[-1]) / ".agents/plugins/service/agents" and mode in ("wb", "xb"):
        raise OSError("simulated interruption")
    return original_open(path, mode, *args, **kwargs)
Path.open = fail
runpy.run_path(sys.argv[0], run_name="__main__")
"""
        result = subprocess.run([sys.executable, "-B", "-c", interrupt, self.source / CONFIG / "sync.py",
                                 "--apply", self.first, self.second], capture_output=True, encoding="utf-8")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("simulated interruption", result.stderr)
        self.assertIn(f"Completed: {self.first}", result.stderr)
        self.assertIn(f"Incomplete: {self.second}", result.stderr)
        self.cli(self.first / CONFIG / "verify.py")
        self.assertFalse((self.second / LOCK).exists())
        role = self.second / ".codex/agents/developer.toml"
        original = role.read_bytes()
        role.write_bytes(b"edited after failure")
        self.assertIn("local changes", self.sync("--apply", self.first, self.second, success=False))
        self.assertEqual(role.read_bytes(), b"edited after failure")
        role.write_bytes(original)
        self.sync("--apply", self.first, self.second)
        self.sync("--check", self.first, self.second)
        self.cli(self.second / CONFIG / "verify.py")

    def test_release_snapshot_and_local_rules(self):
        self.copy_second_project()
        profile = self.second / PROFILE
        profile.write_bytes(profile.read_bytes().replace(b"service", b"client"))
        before = contents(self.first)
        self.sync("--apply", self.first, self.second)
        for root, slug in ((self.first, "service"), (self.second, "client")):
            lock = root / LOCK
            self.assertTrue(lock.exists(), "A synchronized project must record a release lock")
            metadata = tomllib.loads(lock.read_text(encoding="utf-8"))
            self.assertEqual(metadata["source"], "trinamntn08/agents-config-template")
            self.assertEqual(metadata["commit"], self.revision)
            self.assertRegex(metadata["sha256"], "^[0-9a-f]{64}$")
            self.assertEqual(metadata["version"], (self.source / CONFIG / "VERSION").read_text().strip())
            self.assertEqual(metadata["files"], sorted(set(metadata["files"])))
            self.assertLess({CONFIG + "/VERSION", "tools/agent_usage.py"}, set(metadata["files"]))
            self.assertNotIn(CONFIG + "/sync.py", metadata["files"])
            self.assertTrue(all((root / name).is_file() for name in metadata["files"]))
            self.assertEqual(metadata["outputs"], sorted(set(metadata["outputs"])))
            self.assertLess({"AGENTS.md", ".claude/agents/developer.md", "tools/agent_usage.py",
                             f".claude/skills/{slug}-implement/SKILL.md",
                             f".agents/plugins/{slug}/agents/reviewer.md"}, set(metadata["outputs"]))
            # Project files and a style file that stays local are not outputs.
            self.assertFalse({PROFILE, LOCK, ".clang-format", "docs/agents/project.md"} & set(metadata["outputs"]))
            self.assertTrue(all((root / name).is_file() for name in metadata["outputs"]))
            self.assertTrue((root / f".agents/skills/{slug}-implement/SKILL.md").is_file())
            self.assertTrue((root / "tools/agent_usage.py").is_file())
            self.assertFalse((root / "tools/private.py").exists())
            self.assertFalse((root / "tools/test_sync.py").exists())
            self.assertFalse((root / CONFIG / "sync.py").exists())
            self.assertFalse((root / CONFIG / "migrate_v2.py").exists())
            guide = (root / "AGENTS.md").read_bytes()
            self.assertTrue(guide.startswith(b"Local instructions\r\n<!-- shared-agents:start -->\r\n"))
            self.assertTrue(guide.endswith(b"<!-- shared-agents:end -->\r\nLocal policy."))
            workflow = (root / "docs/agents/workflow.md").read_bytes()
            for command in (b"tools/agent_usage.py --codex --task", b"tools/agent_usage.py --task",
                            b"tools/run_read_only.py --usage"):
                self.assertIn(command, workflow)
                script, *options = command.decode().split()
                help_text = self.cli(root / script, "--help")
                for option in options:
                    self.assertIn(option, help_text)
            self.cli(root / CONFIG / "verify.py")
        for path in (PROFILE, ".claude/settings.json", "docs/agents/project.md"):
            self.assertEqual((self.first / path).read_bytes(), before[path])
        self.assertNotEqual((self.first / LOCK).read_bytes(), (self.second / LOCK).read_bytes())
        self.sync("--check", self.first, self.second)
        self.assertFalse(self.sync("--apply", self.first, self.second).strip())

    def test_sync_pins_clang_format_default_but_keeps_project_styles(self):
        self.copy_second_project()
        local = b"BasedOnStyle: Google\r\n"
        (self.second / ".clang-format").write_bytes(local)
        self.assertIn(str(self.first / ".clang-format"), self.sync("--dry-run", self.first, self.second))
        self.assertFalse((self.first / ".clang-format").exists())
        self.sync("--apply", self.first, self.second)
        default = self.first / CONFIG / "files/.clang-format.in"
        self.assertEqual((self.first / ".clang-format").read_bytes(), default.read_bytes())
        self.assertEqual((self.second / ".clang-format").read_bytes(), local)
        self.sync("--check", self.first, self.second)
        for root in (self.first, self.second):
            self.cli(root / CONFIG / "verify.py")
        default.write_bytes(local)
        self.assertIn("Shared tooling differs", self.cli(self.first / CONFIG / "verify.py", success=False))

    def test_upgrade_and_rollback(self):
        self.sync("--apply", self.first)
        original = contents(self.first)
        commit(self.first)
        version = self.source / CONFIG / "VERSION"
        major, minor, patch = version.read_text(encoding="utf-8").split(".")
        version.write_bytes(f"{major}.{minor}.{int(patch) + 1}\n".encode())
        with (self.source / CONFIG / "roles.md").open("ab") as out:
            out.write(b"\nA new shared rule.\n")
        commit(self.source)
        self.assertIn(str(self.first / "AGENTS.md"), self.sync("--check", self.first, success=False))
        self.sync("--apply", self.first)
        self.cli(self.first / CONFIG / "verify.py")
        self.assertIn(b"A new shared rule.", (self.first / "AGENTS.md").read_bytes())
        self.assertNotEqual(original[LOCK], (self.first / LOCK).read_bytes())
        commit(self.first)
        git(self.source, "checkout", "-q", self.revision)
        self.sync("--apply", self.first)
        self.assertEqual(contents(self.first), original)

    def test_preview_check_and_invalid_second_project_never_write(self):
        self.copy_second_project()
        before = contents(self.first)
        self.assertIn("template.lock.toml", self.sync("--dry-run", self.first))
        self.assertIn("template.lock.toml", self.sync("--check", self.first, success=False))
        (self.second / "AGENTS.md").write_bytes(b"Missing markers.")
        self.assertIn("markers", self.sync("--apply", self.first, self.second, success=False))
        self.assertEqual(contents(self.first), before)
        git(self.second, "restore", "AGENTS.md")
        (self.second / "tools").write_bytes(b"This prevents creating the tool directory.")
        self.assertIn("directory is a file", self.sync("--apply", self.first, self.second, success=False))
        self.assertEqual(contents(self.first), before)

    def test_local_verification_checks_pin_source_and_client_drift(self):
        self.sync("--apply", self.first)
        verify = self.first / CONFIG / "verify.py"
        for name in (LOCK, CONFIG + "/roles.toml", "tools/run_read_only.py", ".claude/agents/developer.md"):
            with self.subTest(path=name):
                path = self.first / name
                original = path.read_bytes()
                changed = original.replace(self.revision.encode(), b"0" * 40) if name == LOCK else original + b"\n"
                path.write_bytes(changed)
                # A generated client file is stale. Anything else no longer matches the lock.
                generated = name.startswith(".claude")
                self.assertIn("Stale generated files" if generated else "Shared tooling differs",
                              self.cli(verify, success=False))
                self.assertIn(str(Path(name)) if generated else "HEAD must hold the complete pinned release",
                              self.sync("--check", self.first, success=False))
                self.assertEqual(path.read_bytes(), changed)
                path.write_bytes(original)
        (self.first / "tools/check_agents.py").write_bytes(
            (self.first / "tools/check_agents.py").read_bytes().replace(b"\n", b"\r\n"))
        self.cli(verify)
        self.sync("--check", self.first)
        (self.first / LOCK).unlink()
        self.assertIn("template.lock.toml", self.cli(verify, success=False))

    def test_hidden_source_drift_cannot_claim_a_clean_pin(self):
        before = contents(self.first)
        # Private tools run during synchronization, so their hidden edits count as well.
        for path in (CONFIG + "/roles.md", CONFIG + "/migrate_v2.py", CONFIG + "/sync.py"):
            with self.subTest(path=path):
                git(self.source, "update-index", "--assume-unchanged", path)
                original = (self.source / path).read_bytes()
                (self.source / path).write_bytes(original + b"\n# Local modification.\n")
                self.assertEqual(git(self.source, "status", "--porcelain"), "")
                self.assertIn(path, self.sync("--apply", self.first, success=False))
                self.assertEqual(contents(self.first), before)
                (self.source / path).write_bytes(original)

    def test_hidden_target_edits_block_all_writes(self):
        for flag in ("--assume-unchanged", "--skip-worktree"):
            with self.subTest(flag=flag):
                first = self.first.parent / ("first" + flag)
                second = self.first.parent / ("second" + flag)
                for root in (first, second):
                    shutil.copytree(self.fixture, root)
                git(second, "update-index", flag, "AGENTS.md")
                with (second / "AGENTS.md").open("ab") as out:
                    out.write(b"\nLocal modification.")
                self.assertEqual(git(second, "status", "--porcelain"), "")
                before = contents(first), contents(second)
                self.assertIn("AGENTS.md", self.sync("--apply", first, second, success=False))
                self.assertEqual((contents(first), contents(second)), before)

    def test_ignored_identical_addition_cannot_enter_the_lock(self):
        self.sync("--apply", self.first)
        commit(self.first)
        self.extended_release()
        name = "tools/audit.py"
        (self.first / ".gitignore").write_bytes(b"tools/audit.py\n")
        shutil.copyfile(self.source / name, self.first / name)
        before = contents(self.first)
        for mode in ("--dry-run", "--check", "--apply"):
            error = self.sync(mode, self.first, success=False)
            self.assertIn("ignored release paths", error)
            self.assertIn(name, error)
            self.assertEqual(contents(self.first), before)
        # An interrupted upgrade can safely reuse the same file once Git can see it.
        (self.first / ".gitignore").write_bytes(b"")
        self.sync("--apply", self.first)
        self.sync("--check", self.first)
        self.cli(self.first / CONFIG / "verify.py")

    def test_hidden_identical_addition_cannot_enter_the_lock(self):
        self.sync("--apply", self.first)
        name = "tools/audit.py"
        path = self.first / name
        path.write_bytes(b"project-owned")
        commit(self.first)
        self.extended_release()
        git(self.first, "update-index", "--assume-unchanged", name)
        shutil.copyfile(self.source / name, path)
        before = contents(self.first)
        for mode in ("--dry-run", "--check", "--apply"):
            error = self.sync(mode, self.first, success=False)
            self.assertIn("assume-unchanged", error)
            self.assertIn(name, error)
            self.assertEqual(contents(self.first), before)

    def test_shared_merge_authorization_survives_adoption(self):
        self.sync("--apply", self.first)
        guide = (self.first / "AGENTS.md").read_text(encoding="utf-8")
        shared = guide.split("<!-- shared-agents:start -->")[1].split("<!-- shared-agents:end -->")[0]
        self.assertIn("Merging into main requires separate authorization and the pushed", shared)

    def test_ignored_new_target_blocks_all_writes(self):
        self.copy_second_project()
        ignore = self.second / ".gitignore"
        ignore.write_bytes(b"AGENTS.md\ndocs/agents/template.lock.toml\n")
        before = contents(self.first), contents(self.second)
        self.assertIn(LOCK, self.sync("--apply", self.first, self.second, success=False))
        self.assertEqual((contents(self.first), contents(self.second)), before)
        # Tracked paths matching an ignore rule still participate in updates.
        ignore.write_bytes(b"AGENTS.md\n")
        self.sync("--apply", self.first, self.second)
        self.sync("--check", self.first, self.second)
        # A previously managed guard can still match on disk after being dropped from Git.
        commit(self.second)
        guard = "tools/review_git.py"
        ignore.write_bytes(b"tools/review_git.py\n")
        git(self.second, "rm", "--cached", guard)
        before = contents(self.second)
        for mode in ("--dry-run", "--check", "--apply"):
            error = self.sync(mode, self.second, success=False)
            self.assertIn("ignored release paths", error)
            self.assertIn(guard, error)
            self.assertEqual(contents(self.second), before)

    def test_dirty_source_and_local_edits_are_preserved(self):
        self.copy_second_project()
        before = contents(self.first)
        version = self.source / CONFIG / "VERSION"
        version.write_bytes(b"9.9.9\n")
        self.assertIn("clean, committed template checkout", self.sync("--apply", self.first, success=False))
        self.assertEqual(contents(self.first), before)
        commit(self.source)
        guide = self.first / "AGENTS.md"
        guide.write_bytes(guide.read_bytes() + b"dirty")
        refusal = "refusing to replace local changes in "
        self.assertIn(refusal + "AGENTS.md", self.sync("--apply", self.first, success=False))
        git(self.first, "add", "AGENTS.md")
        self.assertIn(refusal + "AGENTS.md", self.sync("--apply", self.first, success=False))
        self.assertTrue(guide.read_bytes().endswith(b"dirty"))
        local = self.second / "CLAUDE.md"
        local.write_bytes(b"untracked")
        self.assertIn(refusal + "CLAUDE.md", self.sync("--apply", self.second, success=False))
        self.assertEqual(local.read_bytes(), b"untracked")

    def test_reject_wrong_roots_redirects_and_stale_roles(self):
        self.copy_second_project()
        self.assertIn("cannot be its own target", self.sync("--apply", self.source, success=False))
        self.assertIn("Expected a Git checkout root", self.sync("--apply", self.first / "docs", success=False))
        old = self.second / ".codex/read-only/graph-tester.toml"
        old.parent.mkdir(parents=True)
        old.write_bytes(b"Old name")
        commit(self.second)
        self.assertIn("graph-tester", self.sync("--apply", self.second, success=False))
        git(self.second, "mv", ".codex/read-only/graph-tester.toml", ".codex/read-only/domain-tester.toml")
        self.assertIn("domain-tester", self.sync("--apply", self.second, success=False))
        outside = self.source.parent / "outside"
        outside.write_bytes(b"private")
        (self.first / LOCK).hardlink_to(outside)
        self.assertIn("Refusing redirected lock", self.sync("--apply", self.first, success=False))
        self.assertEqual(outside.read_bytes(), b"private")
