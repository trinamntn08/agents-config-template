"""Exercise release synchronization using disposable Git repositories."""

from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest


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

    def test_require_protection_for_adoption_but_allow_legacy_upgrades(self):
        self.sync("--apply", self.first)
        for root in (self.first, self.second):
            profile = root / PROFILE
            profile.write_bytes(profile.read_bytes().replace(b"git_protection = true\n", b""))
            commit(root)
        before = contents(self.second)
        self.assertIn("git_protection", self.sync("--apply", self.second, success=False))
        self.assertEqual(contents(self.second), before)
        (self.source / CONFIG / "VERSION").write_bytes(b"9.0.0\n")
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
        role = self.second / ".codex/agents/ui-developer.toml"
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
            self.assertTrue((root / f".agents/skills/{slug}-tdd/SKILL.md").is_file())
            self.assertTrue((root / "tools/agent_usage.py").is_file())
            self.assertFalse((root / "tools/private.py").exists())
            self.assertFalse((root / "tools/test_sync.py").exists())
            self.assertFalse((root / CONFIG / "sync.py").exists())
            guide = (root / "AGENTS.md").read_bytes()
            self.assertTrue(guide.startswith(b"Local instructions\r\n<!-- shared-agents:start -->\r\n"))
            self.assertTrue(guide.endswith(b"<!-- shared-agents:end -->\r\nLocal policy."))
            for command in (b"tools/agent_usage.py --codex --task", b"tools/agent_usage.py --task",
                            b"tools/run_read_only.py --usage"):
                self.assertIn(command, guide)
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
        major = int(version.read_text(encoding="utf-8").split(".")[0])
        version.write_bytes(f"{major + 1}.0.0\n".encode())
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
        for name in (LOCK, CONFIG + "/roles.toml", "tools/run_read_only.py", ".claude/agents/ui-developer.md"):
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

    def test_developer_roles_require_unmodified_staged_renames(self):
        renames = []
        for folder, suffix in ((".codex/agents", ".toml"), (".claude/agents", ".md"),
                               (".agents/plugins/service/agents", ".md")):
            (self.first / folder).mkdir(parents=True)
            for old, new in (("ui-builder", "ui-developer"), ("domain-builder", "core-developer"),
                             ("tdd-engineer", "test-developer")):
                source = f"{folder}/{old}{suffix}"
                (self.first / source).write_bytes(source.encode())
                renames.append((source, f"{folder}/{new}{suffix}"))
        commit(self.first)
        before = contents(self.first)
        self.assertIn("ui-builder", self.sync("--apply", self.first, success=False))
        self.assertEqual(contents(self.first), before)

        for source, target in renames:
            git(self.first, "mv", source, target)
        edited = self.first / ".codex/agents/ui-developer.toml"
        edited.write_bytes(b"Local change")
        before = contents(self.first)
        self.assertIn("refusing to replace local changes", self.sync("--apply", self.first, success=False))
        self.assertEqual(contents(self.first), before)
        git(self.first, "restore", ".codex/agents/ui-developer.toml")
        self.sync("--apply", self.first)
        self.sync("--check", self.first)

    def test_reject_wrong_roots_redirects_and_stale_roles(self):
        self.sync("--apply", self.source, success=False)
        self.sync("--apply", self.first / "docs", success=False)
        old = self.second / ".codex/read-only/graph-tester.toml"
        old.parent.mkdir(parents=True)
        old.write_bytes(b"Old name")
        commit(self.second)
        self.assertIn("graph-tester", self.sync("--apply", self.second, success=False))
        git(self.second, "mv", ".codex/read-only/graph-tester.toml", ".codex/read-only/domain-tester.toml")
        self.sync("--apply", self.second)
        outside = self.source.parent / "outside"
        outside.write_bytes(b"private")
        (self.first / LOCK).hardlink_to(outside)
        self.sync("--apply", self.first, success=False)
        self.assertEqual(outside.read_bytes(), b"private")
