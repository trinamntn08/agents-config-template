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
    return git(root, "rev-parse", "HEAD")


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
        cls.revision = commit(cls.template)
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
        base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.source = base / "source"
        self.first = base / "first"
        self.second = base / "second"
        for src, dst in ((self.template, self.source), (self.fixture, self.first), (self.fixture, self.second)):
            shutil.copytree(src, dst)

    def cli(self, script, *args, success=True):
        result = subprocess.run([sys.executable, script, *args], cwd=self.first, capture_output=True,
                                encoding="utf-8", errors="replace")
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode == 0, success, output)
        return output

    def sync(self, *args, success=True):
        return self.cli(self.source / CONFIG / "sync.py", *args, success=success)

    def legacy_project(self):
        # Pin the v2 inventory independently of the current generator.
        (self.source / CONFIG / "VERSION").write_bytes(b"3.0.0\n")
        git(self.source, "add", ".")
        git(self.source, "commit", "--allow-empty", "-qm", "v3")
        names = []
        definitions = []
        for role in ("ui-developer", "core-developer", "test-developer",
                     "ui-tester", "domain-tester", "change-reviewer"):
            definitions.append(f'[{role}]\ndescription = "Use {{{{project}}}}"\ninstructions = "Read guidance."\n')
            for name, value in generate.role_files(role, "Use Service", "Read guidance.", "service", legacy_v2=True):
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
        git(self.first, "revert", "--no-edit", commit(self.first))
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
                revision = commit(self.first)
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
        base = dict(version="3.0.0", source="trinamntn08/agents-config-template",
                    commit="a" * 40, sha256="d" * 64)
        for pin in ({}, {"version": "3.0.0"}, dict(base, version="1.0.0"),
                    dict(base, version="3.bad"), dict(base, version="4.0.0"),
                    dict(base, source="other"), dict(base, commit="bad"), dict(base, sha256="bad")):
            with self.subTest(pin=pin):
                (self.first / LOCK).write_bytes("".join(f'{k} = "{v}"\n' for k, v in pin.items()).encode())
                commit(self.first)
                before = contents(self.first)
                self.assertIn("pin", self.sync("--apply", self.first, success=False))
                self.assertEqual(contents(self.first), before)

    def test_copied_pin_is_not_proof_of_installation(self):
        self.sync("--apply", self.first)
        shutil.copyfile(self.first / LOCK, self.second / LOCK)
        (self.second / "docs/agents/ui.md").write_bytes(b"Local UI conventions")
        (self.second / PROFILE).write_bytes((self.second / PROFILE).read_bytes().replace(
            b"git_protection = true\n", b""))
        commit(self.second)
        before = contents(self.second)
        for mode in ("--dry-run", "--check", "--apply"):
            self.assertIn("pin", self.sync(mode, self.second, success=False))
            self.assertEqual(contents(self.second), before)

    def test_same_major_upgrade_checks_committed_snapshot_and_allows_retry(self):
        self.sync("--apply", self.first)
        commit(self.first)
        path = self.first / CONFIG / "roles.md"
        path.write_bytes(b"Overridden managed file")
        revision = commit(self.first)
        self.assertIn("pin", self.sync("--apply", self.first, success=False))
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

    def test_staged_retirement_cannot_hide_committed_profile_edits(self):
        names = self.legacy_project()
        for name in (".codex/agents/ui-developer.toml", ".claude/agents/test-developer.md",
                     ".agents/plugins/service/agents/change-reviewer.md"):
            with self.subTest(name=name):
                path = self.first / name
                path.write_bytes(path.read_bytes() + b"\nLocal edits")
                revision = commit(self.first)
                git(self.first, "rm", "-q", "--", *names)
                before = contents(self.first)
                self.assertIn(name, self.sync("--apply", "--migrate-v2", self.first, success=False))
                self.assertEqual(contents(self.first), before)
                git(self.first, "restore", "--staged", "--worktree", "--", *names)
                git(self.first, "revert", "--no-edit", revision)

    def test_require_protection_for_adoption_but_allow_legacy_upgrades(self):
        self.sync("--apply", self.first)
        for root in (self.first, self.second):
            profile = root / PROFILE
            profile.write_bytes(profile.read_bytes().replace(b"git_protection = true\n", b""))
            commit(root)
        before = contents(self.second)
        self.assertIn("git_protection", self.sync("--apply", self.second, success=False))
        self.assertEqual(contents(self.second), before)
        (self.source / CONFIG / "VERSION").write_bytes(b"3.9.0\n")
        commit(self.source)
        self.sync("--apply", self.first)
        self.sync("--check", self.first)
        self.assertEqual((self.first / PROFILE).read_bytes(), before[PROFILE])

    def test_interrupted_sync_reports_partial_project_and_retries_safely(self):
        # Stop just before the second project's third file, after the first project completed.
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
            self.assertTrue((root / f".agents/skills/{slug}-implement/SKILL.md").is_file())
            self.assertTrue((root / "tools/agent_usage.py").is_file())
            self.assertFalse((root / "tools/private.py").exists())
            self.assertFalse((root / "tools/test_sync.py").exists())
            self.assertFalse((root / CONFIG / "sync.py").exists())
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
        self.sync("--check", self.first, self.second)
        self.assertFalse(self.sync("--apply", self.first, self.second).strip())

    def test_sync_pins_clang_format_default_but_keeps_project_styles(self):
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
        self.cli(self.first / CONFIG / "verify.py", success=False)

    def test_upgrade_and_rollback(self):
        self.sync("--apply", self.first)
        original = contents(self.first)
        commit(self.first)
        version = self.source / CONFIG / "VERSION"
        major, minor, _ = version.read_text(encoding="utf-8").split(".")
        version.write_bytes(f"{major}.{int(minor) + 1}.0\n".encode())
        with (self.source / CONFIG / "roles.md").open("ab") as out:
            out.write(b"\nA new shared rule.\n")
        commit(self.source)
        self.sync("--check", self.first, success=False)
        self.sync("--apply", self.first)
        self.cli(self.first / CONFIG / "verify.py")
        self.assertIn(b"A new shared rule.", (self.first / "AGENTS.md").read_bytes())
        self.assertNotEqual(original[LOCK], (self.first / LOCK).read_bytes())
        commit(self.first)
        git(self.source, "checkout", "-q", self.revision)
        self.sync("--apply", self.first)
        self.assertEqual(contents(self.first), original)

    def test_preview_check_and_invalid_second_project_never_write(self):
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
                self.cli(verify, success=False)
                self.sync("--check", self.first, success=False)
                self.assertEqual(path.read_bytes(), changed)
                path.write_bytes(original)
        (self.first / "tools/check_agents.py").write_bytes(
            (self.first / "tools/check_agents.py").read_bytes().replace(b"\n", b"\r\n"))
        self.cli(verify)
        self.sync("--check", self.first)
        (self.first / LOCK).unlink()
        self.cli(verify, success=False)

    def test_hidden_source_drift_cannot_claim_a_clean_pin(self):
        path = CONFIG + "/roles.md"
        git(self.source, "update-index", "--assume-unchanged", path)
        with (self.source / path).open("ab") as out:
            out.write(b"\nLocal modification.\n")
        self.assertEqual(git(self.source, "status", "--porcelain"), "")
        before = contents(self.first)
        self.assertIn(path, self.sync("--apply", self.first, success=False))
        self.assertEqual(contents(self.first), before)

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

    def test_ignored_new_target_blocks_all_writes(self):
        ignore = self.second / ".gitignore"
        ignore.write_bytes(b"AGENTS.md\ndocs/agents/template.lock.toml\n")
        before = contents(self.first), contents(self.second)
        self.assertIn(LOCK, self.sync("--apply", self.first, self.second, success=False))
        self.assertEqual((contents(self.first), contents(self.second)), before)
        # Tracked paths matching an ignore rule still participate in updates.
        ignore.write_bytes(b"AGENTS.md\n")
        self.sync("--apply", self.first, self.second)
        self.sync("--check", self.first, self.second)

    def test_dirty_source_and_local_edits_are_preserved(self):
        before = contents(self.first)
        version = self.source / CONFIG / "VERSION"
        version.write_bytes(b"9.9.9\n")
        self.sync("--apply", self.first, success=False)
        self.assertEqual(contents(self.first), before)
        commit(self.source)
        guide = self.first / "AGENTS.md"
        guide.write_bytes(guide.read_bytes() + b"dirty")
        self.sync("--apply", self.first, success=False)
        git(self.first, "add", "AGENTS.md")
        self.sync("--apply", self.first, success=False)
        self.assertTrue(guide.read_bytes().endswith(b"dirty"))
        local = self.second / "CLAUDE.md"
        local.write_bytes(b"untracked")
        self.sync("--apply", self.second, success=False)
        self.assertEqual(local.read_bytes(), b"untracked")

    def test_reject_wrong_roots_redirects_and_stale_roles(self):
        self.sync("--apply", self.source, success=False)
        self.sync("--apply", self.first / "docs", success=False)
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
        self.sync("--apply", self.first, success=False)
        self.assertEqual(outside.read_bytes(), b"private")
