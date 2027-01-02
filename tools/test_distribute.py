"""Test release selection and preparation in disposable template and project checkouts."""

import ctypes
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
    from .test_sync import CONFIG, LOCK, PROFILE, commit, contents, git
else:
    from test_sync import CONFIG, LOCK, PROFILE, commit, contents, git


VERSION = CONFIG + "/VERSION"
TARGETS = CONFIG + "/targets.toml"
REPO = "trinamntn08/SmartSmash"
PROJECT = dict(repository=REPO, name="SmartSmash", branch="main")
MATRIX = f"""[[targets]]
repository = "{REPO}"
branch = "main"
enabled = true

[[targets]]
repository = "trinamntn08/SmartFlow-Sandbox"
branch = "main"
enabled = false
"""


def publish_main(root):
    commit(root)
    git(root, "update-ref", "refs/remotes/origin/main", "HEAD")


class DistributionWorkflowTests(unittest.TestCase):
    def setUp(self):
        workflow = Path(__file__).resolve().parents[1] / ".github/workflows/distribute-release.yml"
        self.workflow = workflow.read_text(encoding="utf-8")
        validate_job = self.workflow.split("\n  validate:\n", 1)[1]
        self.guard = validate_job.split("\n    runs-on:", 1)[0]

    def test_validation_admits_the_public_template(self):
        self.assertNotRegex(self.guard, r"\bgithub\.event\.repository\.(private|visibility)\b",
                            "Repository visibility must not skip the canonical release workflow")

    def test_validation_remains_scoped_to_trusted_events(self):
        self.assertIn("github.repository == 'trinamntn08/agents-config-template'", self.guard)
        self.assertIn("github.event_name == 'release' && !github.event.release.prerelease", self.guard)
        self.assertIn("github.event_name == 'workflow_dispatch' && github.ref == 'refs/heads/main'",
                      self.guard)

    def test_pushes_preview_snapshots_by_default(self):
        self.assertIn("push:\n    branches: [main]", self.workflow)
        self.assertIn("github.event_name == 'push'", self.guard)
        self.assertIn("vars.AGENT_SNAPSHOT_AUTO_PUBLISH == 'true'", self.workflow)
        self.assertIn("github.event.inputs.dry_run == 'false'", self.workflow)
        self.assertIn("type: boolean\n        default: true", self.workflow)
        self.assertIn('elif [[ "$PUBLISH" != true ]]; then', self.workflow)

    def test_distinct_snapshot_commits_have_distinct_concurrency_groups(self):
        group = next(line for line in self.workflow.splitlines() if line.strip().startswith("group: agents-"))
        self.assertIn("github.event.release.tag_name || inputs.tag || needs.validate.outputs.commit", group)


class DistributionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = Path(cls.enterClassContext(tempfile.TemporaryDirectory()))
        cls.template = base / "template"
        cls.consumer = base / "consumer"
        shutil.copytree(Path(__file__).parent, cls.template / "tools",
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        (cls.template / VERSION).write_bytes(b"1.0.0\n")
        (cls.template / TARGETS).write_bytes(MATRIX.encode())
        git(cls.template, "init", "-q")
        publish_main(cls.template)
        cls.old = git(cls.template, "rev-parse", "HEAD")
        git(cls.template, "tag", "v1.0.0")

        (cls.consumer / PROFILE).parent.mkdir(parents=True)
        (cls.consumer / PROFILE).write_bytes(
            b'project = "Service"\nslug = "service"\nchecks = "checks"\ngit = "policy"\ngit_protection = true\n')
        (cls.consumer / "AGENTS.md").write_bytes(
            b"Local\r\n<!-- shared-agents:start -->\r\nold\r\n<!-- shared-agents:end -->\r\nEnd.")
        git(cls.consumer, "init", "-q")
        git(cls.consumer, "remote", "add", "origin", f"https://github.com/{REPO}.git")
        commit(cls.consumer)
        subprocess.run([sys.executable, "-B", cls.template / CONFIG / "sync.py", "--apply", cls.consumer],
                       capture_output=True, check=True)
        (cls.consumer / CONFIG / "sync.py").write_bytes(b'raise RuntimeError("untrusted")')
        publish_main(cls.consumer)
        cls.base_sha = git(cls.consumer, "rev-parse", "HEAD")
        (cls.template / VERSION).write_bytes(b"1.1.0\n")
        with (cls.template / CONFIG / "roles.md").open("ab") as out:
            out.write(b"\nA new shared rule.\n")
        publish_main(cls.template)
        git(cls.template, "tag", "v1.1.0")

    def setUp(self):
        # The tools report resolved paths. A temporary folder can have a short Windows name.
        base = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.source = base / "template"
        self.target = base / "consumer"
        self.output = base / "out.json"
        shutil.copytree(self.template, self.source)
        shutil.copytree(self.consumer, self.target)

    def cli(self, command, *, tag="v1.1.0", project="SmartSmash", registry=None, error=None, snapshot=False):
        args = [sys.executable, "-B", self.source / CONFIG / "distribute.py", command, "--project", project]
        args.extend(["--registry", registry] if registry else ["--snapshot"] if snapshot else ["--tag", tag])
        if command == "prepare":
            args.extend(["--target", self.target, "--output", self.output])
        result = subprocess.run(args, cwd=self.source, capture_output=True, encoding="utf-8")
        if error:
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(error, result.stderr)
            # A crash is not a refusal.
            self.assertTrue(result.stderr.startswith("Distribution failed: "), result.stderr)
            self.assertNotIn("Traceback", result.stderr)
            return
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(self.output.read_text(encoding="utf-8") if command == "prepare" else result.stdout)

    def test_compare_uses_selected_registry_and_shared_validation(self):
        registry = self.target / TARGETS
        self.cli("compare-targets", registry=registry, error="targets.toml")
        registry.write_text(MATRIX.replace("SmartSmash", "NewApp"), encoding="utf-8")
        expected = dict(repository="trinamntn08/NewApp", name="NewApp", branch="main")
        for project in ("NewApp", "all", "both"):
            result = self.cli("compare-targets", registry=registry, project=project)
            self.assertEqual(result, {"include": [expected]})
        self.cli("compare-targets", registry=registry, project="SmartFlow-Sandbox", error="enabled")
        registry.write_text(MATRIX.replace(REPO, "other/SmartSmash"), encoding="utf-8")
        self.cli("compare-targets", registry=registry, error="repository")

    def test_compare_refuses_a_linked_registry(self):
        registry = self.target.parent / "registry.toml"
        registry.write_text(MATRIX, encoding="utf-8")
        link = self.target.parent / "link.toml"
        try:
            link.symlink_to(registry)
        except OSError as error:
            self.skipTest(f"Cannot create a symbolic link: {error}")
        self.cli("compare-targets", registry=link, error="redirected")

    @unittest.skipUnless(sys.platform == "win32", "Only Windows has short names")
    def test_compare_accepts_a_short_windows_name(self):
        registry = self.target.parent / "long registry name.toml"
        registry.write_text(MATRIX, encoding="utf-8")
        buffer = ctypes.create_unicode_buffer(32768)
        ctypes.windll.kernel32.GetShortPathNameW(str(registry), buffer, len(buffer))
        if Path(buffer.value).name in ("", registry.name):
            self.skipTest("This volume has no short names")
        # A short name is an alias for the same file, not a redirect.
        result = self.cli("compare-targets", registry=buffer.value)
        self.assertEqual([item["name"] for item in result["include"]], ["SmartSmash"])

    def test_release_registry_selects_individual_projects_and_all(self):
        shutil.copyfile(Path(__file__).resolve().parents[1] / TARGETS, self.source / TARGETS)
        publish_main(self.source)
        git(self.source, "tag", "-f", "v1.1.0")
        registry = tomllib.loads((self.source / TARGETS).read_text(encoding="utf-8"))
        projects = [dict(repository=item["repository"], name=item["repository"].split("/")[1],
                         branch=item["branch"]) for item in registry["targets"] if item["enabled"]]
        for project in projects:
            with self.subTest(name=project["name"]):
                self.assertEqual(self.cli("targets", project=project["name"]), {"include": [project]})
        for alias in ("all", "both"):
            with self.subTest(alias=alias):
                self.assertCountEqual(self.cli("targets", project=alias)["include"], projects)

    def test_prepare_requires_a_single_named_project(self):
        for alias in ("all", "both"):
            with self.subTest(alias=alias):
                self.cli("prepare", project=alias, error="one named project")
                self.assertFalse(self.output.exists())

    def test_collective_selectors_are_reserved_repository_names(self):
        for name in ("All", "Both"):
            with self.subTest(name=name):
                registry = MATRIX.replace("SmartFlow-Sandbox", name)
                (self.source / TARGETS).write_bytes(registry.encode())
                publish_main(self.source)
                git(self.source, "tag", "-f", "v1.1.0")
                self.cli("targets", error="Invalid or duplicate target")

    def test_select_only_enabled_targets(self):
        for project in ("all", "both", "SmartSmash"):
            self.assertEqual(self.cli("targets", project=project), {"include": [PROJECT]})
        self.cli("targets", project="SmartFlow-Sandbox", error="enabled")

    def test_reject_foreign_owner(self):
        (self.source / TARGETS).write_bytes(MATRIX.replace(REPO, "other/SmartSmash").encode())
        publish_main(self.source)
        git(self.source, "tag", "-f", "v1.1.0")
        self.cli("targets", error="repository")

    def test_select_only_committed_targets(self):
        git(self.source, "update-index", "--assume-unchanged", TARGETS)
        (self.source / TARGETS).write_bytes(MATRIX.replace("enabled = false", "enabled = true").encode())
        self.assertEqual(git(self.source, "status", "--porcelain"), "")
        self.cli("targets", project="both", error=TARGETS)

    def test_wip_snapshots_cannot_be_distributed_as_stable(self):
        for tag in ("v0.0.1", "v0.0.2"):
            self.cli("targets", tag=tag, error="WIP")

    def test_require_exact_stable_main_release(self):
        for tag in ("v1.1.0-rc.1", "v01.1.0", "v1.1.0\n"):
            self.cli("targets", tag=tag, error="stable")
        self.cli("targets", tag="v1.0.0", error="HEAD")
        git(self.source, "tag", "v1.2.0")
        self.cli("targets", tag="v1.2.0", error="VERSION")
        git(self.source, "update-ref", "refs/remotes/origin/main", self.old)
        self.cli("targets", error="origin/main")

    def test_prepare_preserves_local_rules_and_retry_is_empty_after_merge(self):
        before = contents(self.target)
        report = self.cli("prepare")
        changed = sorted(["AGENTS.md", LOCK, VERSION, CONFIG + "/roles.md"])
        manifest = {name: {"sha256": hashlib.sha256((self.target / name).read_bytes()).hexdigest(),
                           "mode": "100644"} for name in changed}
        self.assertEqual(report, dict(repository=REPO, branch="main", base_sha=self.base_sha,
                                      version="1.1.0", previous_version="1.0.0", files=changed, manifest=manifest))
        after = contents(self.target)
        self.assertEqual(sorted(name for name, value in after.items() if before.get(name) != value), changed)
        self.assertTrue(after["AGENTS.md"].startswith(b"Local\r\n<!-- shared-agents:start -->\r\n"))
        self.assertTrue(after["AGENTS.md"].endswith(b"<!-- shared-agents:end -->\r\nEnd."))
        self.assertIn(b"A new shared rule.", after["AGENTS.md"])
        self.assertNotIn(TARGETS, after)
        publish_main(self.target)
        self.output.unlink()
        retry = self.cli("prepare")
        self.assertEqual(retry["files"], [])
        self.assertEqual(retry["manifest"], {})
        self.assertEqual(contents(self.target), after)

    def test_reject_drift_without_writing(self):
        with (self.target / ".claude/agents/developer.md").open("ab") as out:
            out.write(b"Drift")
        publish_main(self.target)
        before = contents(self.target)
        self.cli("prepare", error=str(self.target / ".claude/agents/developer.md"))
        self.assertEqual(contents(self.target), before)
        self.assertFalse(self.output.exists())

    def start_snapshot(self):
        git(self.source, "checkout", "--detach", self.old)
        (self.source / VERSION).write_bytes(b"0.1.0\n")
        # This branch represents the published v0.1.0 and its main-line descendants.
        publish_main(self.source)
        git(self.source, "tag", "v0.1.0")
        # Install the baseline in a fresh project so the legacy 1.x fixture never needs a migration.
        self.target = self.target.with_name("snapshot-consumer")
        self.target.mkdir()
        for path in (PROFILE, "AGENTS.md"):
            (self.target / path).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(self.consumer / path, self.target / path)
        git(self.target, "init", "-q")
        git(self.target, "remote", "add", "origin", f"https://github.com/{REPO}.git")
        commit(self.target)
        subprocess.run([sys.executable, "-B", self.source / CONFIG / "sync.py", "--apply", self.target],
                       capture_output=True, check=True)
        publish_main(self.target)
        with (self.source / CONFIG / "roles.md").open("ab") as out:
            out.write(b"\nSnapshot rule.\n")
        publish_main(self.source)
        return git(self.source, "rev-parse", "HEAD")

    def test_snapshot_and_upgrade_to_next_tag(self):
        commit_sha = self.start_snapshot()
        git(self.source, "update-ref", "refs/remotes/origin/main", "v0.1.0^{commit}")
        self.cli("targets", snapshot=True, error="origin/main")
        git(self.source, "update-ref", "refs/remotes/origin/main", commit_sha)
        self.assertEqual(self.cli("targets", snapshot=True), {"include": [PROJECT]})
        report = self.cli("prepare", snapshot=True)
        self.assertEqual(report["version"], "0.1.0")
        self.assertEqual(report["previous_version"], "0.1.0")
        self.assertEqual(report["snapshot_commit"], commit_sha)
        self.assertIn(LOCK, report["files"])
        self.assertNotIn(VERSION, report["files"])
        self.assertIn(b"Snapshot rule.", (self.target / "AGENTS.md").read_bytes())
        self.assertEqual(tomllib.loads((self.target / LOCK).read_text())["commit"], commit_sha)
        publish_main(self.target)
        self.output.unlink()
        self.assertEqual(self.cli("prepare", snapshot=True)["files"], [])
        self.output.unlink()
        lock = self.target / LOCK
        valid = lock.read_bytes()
        lock.write_bytes(valid.replace(commit_sha.encode(), self.old.encode()))
        publish_main(self.target)
        self.cli("prepare", snapshot=True, error="trusted main snapshot")
        self.assertFalse(self.output.exists())
        lock.write_bytes(valid)
        publish_main(self.target)
        git(self.source, "checkout", "--detach", "v0.1.0")
        self.cli("prepare", tag="v0.1.0", error="ancestor")

        git(self.source, "checkout", "--detach", commit_sha)
        (self.source / "side-branch").write_text("Merged side history", encoding="utf-8")
        commit(self.source)
        side = git(self.source, "rev-parse", "HEAD")
        git(self.source, "checkout", "--detach", commit_sha)
        git(self.source, "-c", "user.name=Test", "-c", "user.email=test@example.com",
            "merge", "--no-ff", "-s", "ours", "-m", "Merge reviewed changes", side)
        latest = git(self.source, "rev-parse", "HEAD")
        git(self.source, "update-ref", "refs/remotes/origin/main", latest)
        git(self.source, "checkout", "--detach", side)
        self.cli("targets", snapshot=True, error="origin/main")
        git(self.source, "checkout", "--detach", latest)
        report = self.cli("prepare", snapshot=True)
        self.assertEqual(report["snapshot_commit"], latest)
        self.assertEqual(tomllib.loads(lock.read_text())["commit"], latest)
        publish_main(self.target)
        self.output.unlink()

        (self.source / VERSION).write_bytes(b"0.1.1\n")
        publish_main(self.source)
        git(self.source, "tag", "v0.1.1")
        report = self.cli("prepare", tag="v0.1.1")
        self.assertEqual(report["version"], "0.1.1")
        self.assertEqual(report["previous_version"], "0.1.0")
        self.assertIn(VERSION, report["files"])
        self.assertNotIn("snapshot_commit", report)

    def test_reject_downgrade_and_changed_pin(self):
        lock = self.target / LOCK
        original = lock.read_bytes()
        for old, new, error in ((b"1.0.0", b"2.0.0", "downgrade"),
                                (self.old.encode(), b"0" * 40, "commit")):
            lock.write_bytes(original.replace(old, new))
            publish_main(self.target)
            self.cli("prepare", error=error)
            self.assertEqual(lock.read_bytes(), original.replace(old, new))
            self.assertFalse(self.output.exists())

    def test_require_clean_matching_target_and_external_output(self):
        self.output = self.target / "unsafe.json"
        self.cli("prepare", error="outside")
        self.assertFalse(self.output.exists())
        self.output = self.target.parent / "out.json"
        (self.target / "untracked").write_bytes(b"local")
        self.cli("prepare", error="clean")
        commit(self.target)
        self.cli("prepare", error="origin/main")
        git(self.target, "remote", "set-url", "origin", "https://github.com/other/SmartSmash")
        self.cli("prepare", error="repository")
        self.assertFalse(self.output.exists())
