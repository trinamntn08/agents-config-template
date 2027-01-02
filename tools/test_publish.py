"""Exercise the publication CLI with a disposable project and simulated GitHub responses."""

from contextlib import redirect_stderr, redirect_stdout
import hashlib
from io import StringIO
import json
from pathlib import Path
import runpy
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch


SCRIPT = Path(__file__).parent / "agent_config/publish.py"
REPO = "trinamntn08/SmartSmash"
BRANCH = "automation/agents-config-v1.1.0"
BASE = "a" * 40
TITLE = "chore(agents): update shared configuration to v1.1.0"
VERSION = "tools/agent_config/VERSION"
LOCK = "docs/agents/template.lock.toml"
URL = f"https://github.com/{REPO}/pull/3"


def pull(number, branch, repo=REPO):
    return {"number": number, "html_url": f"https://github.com/{REPO}/pull/{number}",
            "state": "open", "base": {"ref": "main", "sha": BASE}, "auto_merge": None,
            "head": {"ref": branch, "repo": {"full_name": repo}, "sha": "commit"}}


class PublishTests(unittest.TestCase):
    def setUp(self):
        self.target = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        for name, content in ((VERSION, b"1.1.0\n"), (LOCK, b"lock\n"),
                              ("AGENTS.md", b"<!-- shared-agents:start -->\n<!-- shared-agents:end -->\n"),
                              ("docs/agents/project.toml",
                               b'project="Demo"\nslug="demo"\nchecks="check"\ngit="git"\n')):
            path = self.target / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
        self.plan = dict(repository=REPO, branch="main", base_sha=BASE,
                         version="1.1.0", previous_version="1.0.0", files=[LOCK, VERSION],
                         manifest={name: self.metadata(name) for name in (LOCK, VERSION)})
        self.base = BASE
        self.ref = None
        self.commit = None
        self.existing = []
        self.posts = []
        self.refusal = None
        self.change_ref = False
        self.change_on_retry = {}
        self.move_main = False
        self.branch = BRANCH
        self.repository = REPO

    def metadata(self, name):
        return dict(mode="100644", sha256=hashlib.sha256((self.target / name).read_bytes()).hexdigest())

    def request(self, method, path, body=None, headers=None):
        self.assertIn(method, ("GET", "POST"))
        self.assertEqual(headers["Authorization"], "Bearer test-token")
        self.assertTrue(path.startswith(f"/repos/{self.repository}/"))
        endpoint = path.split("/", 4)[-1]
        if method == "POST":
            self.posts.append((endpoint, json.loads(body)))
        self.last = endpoint

    def response(self):
        endpoint = self.last
        if endpoint == self.refusal:
            return Mock(status=403, read=lambda: b"test-token")
        if endpoint == "git/ref/heads/main":
            data = {"object": {"sha": self.base}}
        elif endpoint == f"git/ref/heads/{self.branch}":
            if not self.ref:
                return Mock(status=404, read=lambda: b"")
            data = {"object": {"sha": self.ref}}
        elif endpoint == f"git/commits/{BASE}":
            data = {"tree": {"sha": "original"}}
        elif endpoint == "git/trees":
            data = {"sha": "updated"}
        elif endpoint == "git/commits":
            self.commit = {"tree": {"sha": "updated"}, "parents": [{"sha": BASE}],
                           "message": self.posts[-1][1]["message"]}
            data = {"sha": "commit"}
        elif endpoint == "git/commits/commit":
            if self.move_main:
                self.base = "b" * 40
            if self.existing:
                self.existing[0].update(self.change_on_retry)
            data = self.commit
        elif endpoint == "pulls/3":
            data = self.existing[0]
        elif endpoint == "git/refs":
            self.ref = "commit"
            data = {}
        elif endpoint.startswith("pulls?") and "head=" in endpoint:
            self.assertIn("state=all", endpoint)
            data = self.existing
        elif endpoint.startswith("pulls?"):
            if self.change_ref:
                self.ref = "changed"
            data = [pull(1, "automation/agents-config-v1.0.1"),
                    pull(2, "automation/agents-config-v1.2.0"),
                    pull(4, "automation/agents-config-v1.0.2", "fork/SmartSmash")]
        elif endpoint == "pulls":
            data = pull(3, self.branch)
            self.existing = [data]
        else:
            self.fail(endpoint)
        return Mock(status=200, read=lambda: json.dumps(data).encode())

    def cli(self, success=True):
        self.assertTrue(SCRIPT.is_file(), "Missing publication CLI")
        plan = self.target / "plan.json"
        plan.write_text(json.dumps(self.plan), encoding="utf-8")
        args = [str(SCRIPT), "--target", str(self.target), "--plan", str(plan)]
        out, err = StringIO(), StringIO()
        with patch("http.client.HTTPSConnection") as connection, patch("os.environ", {"GH_TOKEN": "test-token"}), \
                patch.object(sys, "argv", args), patch.object(sys, "path", [str(SCRIPT.parent), *sys.path]), \
                redirect_stdout(out), redirect_stderr(err), self.assertRaises(SystemExit) as result:
            connection.return_value.request.side_effect = self.request
            connection.return_value.getresponse.side_effect = self.response
            runpy.run_path(str(SCRIPT), run_name="__main__")
        self.assertNotIn("test-token", out.getvalue() + err.getvalue())
        self.assertEqual(result.exception.code, 0 if success else 1, err.getvalue())
        return out.getvalue().strip() if success else err.getvalue()

    def test_publish_new_format_default_after_sync(self):
        style = "BasedOnStyle: LLVM\n"
        (self.target / ".clang-format").write_bytes(style.encode())
        self.plan["files"].insert(0, ".clang-format")
        self.plan["manifest"][".clang-format"] = self.metadata(".clang-format")
        self.assertEqual(self.cli(), URL)
        tree = self.posts[0][1]["tree"]
        self.assertEqual((tree[0]["path"], tree[0]["content"]), (".clang-format", style))

    def test_create_and_retry(self):
        self.assertEqual(self.cli(), URL)
        self.assertEqual([path for path, _ in self.posts], ["git/trees", "git/commits", "git/refs", "pulls"])
        tree, commit, ref, pr = [data for _, data in self.posts]
        self.assertEqual(tree["base_tree"], "original")
        self.assertEqual({e["path"]: e["content"] for e in tree["tree"]}, {VERSION: "1.1.0\n", LOCK: "lock\n"})
        self.assertEqual(commit, {"message": f"{TITLE}\n\nBranch: {BRANCH}", "parents": [BASE], "tree": "updated"})
        self.assertEqual(ref, {"ref": f"refs/heads/{BRANCH}", "sha": "commit"})
        self.assertEqual((pr["head"], pr["base"], pr["title"]), (BRANCH, "main", TITLE))
        for expected in ("v1.0.0", "v1.1.0", "verify.py", "revert", VERSION, LOCK, "#1"):
            self.assertIn(expected, pr["body"])
        for excluded in ("#2", "#4", "agents-config-template"):
            self.assertNotIn(excluded, pr["body"])
        self.posts.clear()
        self.assertEqual(self.cli(), URL)
        self.assertTrue(all(path == "git/trees" for path, _ in self.posts))

    def test_create_and_retry_a_same_version_snapshot(self):
        commit = "b" * 40
        self.branch = "automation/agents-config-snapshot-" + commit
        (self.target / VERSION).write_bytes(b"0.1.0\n")
        (self.target / LOCK).write_text(
            f'source = "trinamntn08/agents-config-template"\nversion = "0.1.0"\ncommit = "{commit}"\n',
            encoding="utf-8")
        self.plan.update(version="0.1.0", previous_version="0.1.0", snapshot_commit=commit,
                         files=[LOCK], manifest={LOCK: self.metadata(LOCK)})
        with patch.dict(self.plan, {"snapshot_commit": "c" * 40}):
            self.assertIn("lock", self.cli(False).lower())
        self.assertFalse(self.posts)
        self.assertEqual(self.cli(), URL)
        pr = self.posts[-1][1]
        self.assertEqual(pr["head"], self.branch)
        self.assertIn(commit, pr["body"])
        self.assertIn("v0.1.0", pr["title"])
        self.posts.clear()
        self.assertEqual(self.cli(), URL)
        self.assertEqual([path for path, _ in self.posts], ["git/trees"])
        self.posts.clear()
        self.commit["tree"]["sha"] = "human-edits"
        self.assertIn("branch", self.cli(False))
        self.assertEqual([path for path, _ in self.posts], ["git/trees"])

    def test_create_and_retry_with_canonical_repository_name_from_github(self):
        self.repository = self.plan["repository"] = REPO.lower()
        self.assertEqual(self.cli(), URL)
        self.assertIn("#1", self.posts[-1][1]["body"])
        self.posts.clear()
        self.assertEqual(self.cli(), URL)
        self.assertEqual([path for path, _ in self.posts], ["git/trees"])

    def test_retry_rechecks_live_pull_and_main_after_branch_validation(self):
        self.assertEqual(self.cli(), URL)
        self.posts.clear()
        pr = pull(3, BRANCH)
        for change in (dict(state="closed"), dict(auto_merge={"merge_method": "merge"}),
                       dict(head=dict(pr["head"], sha="human-edit")),
                       dict(head=dict(pr["head"], ref="feature")),
                       dict(head=dict(pr["head"], repo={"full_name": "fork/SmartSmash"})),
                       dict(base=dict(pr["base"], ref="feature")),
                       dict(base=dict(pr["base"], sha="moved"))):
            with self.subTest(change=change):
                self.existing = [pull(3, BRANCH)]
                self.change_on_retry = change
                self.assertIn("Pull request", self.cli(False))
        self.existing = [pr]
        self.change_on_retry = {}
        self.move_main = True
        self.assertIn("main", self.cli(False))
        self.assertTrue(all(path == "git/trees" for path, _ in self.posts))

    def test_recover_after_pull_failure_and_refuse_changed_branch(self):
        self.refusal = "pulls"
        self.assertIn("403", self.cli(False))
        self.refusal = None
        self.assertEqual(self.cli(), URL)
        self.assertEqual(sum(path == "git/refs" for path, _ in self.posts), 1)
        self.posts.clear()
        self.commit["tree"]["sha"] = "human-edits"
        self.assertIn("branch", self.cli(False))
        self.assertTrue(all(path == "git/trees" for path, _ in self.posts))

    def test_noop_closed_and_moved_base_never_publish(self):
        manifest = self.plan["manifest"]
        self.plan.update(files=[], manifest={}, previous_version="1.1.0")
        self.assertEqual(self.cli(), "")
        self.plan.update(files=[LOCK, VERSION], manifest=manifest, previous_version="1.0.0")
        self.existing = [dict(pull(3, BRANCH), state="closed")]
        self.assertIn("closed", self.cli(False))
        self.existing.clear()
        self.base = "b" * 40
        self.assertIn("main", self.cli(False))
        self.assertFalse(self.posts)

    def test_changed_during_preparation_does_not_open_pull_request(self):
        self.change_ref = True
        self.assertIn("branch", self.cli(False))
        self.assertNotIn("pulls", [path for path, _ in self.posts])

    def test_changed_content_after_preparation_never_publishes(self):
        (self.target / VERSION).write_bytes(b"1.1.1\n")
        self.assertIn("prepare", self.cli(False).lower())
        self.assertFalse(self.posts)

    def test_incomplete_plan_requires_new_preparation(self):
        self.plan["manifest"][VERSION]["mode"] = "100755"
        self.assertIn("prepare", self.cli(False).lower())
        del self.plan["manifest"][VERSION]
        self.assertIn("prepare", self.cli(False).lower())
        self.plan.pop("manifest", None)
        self.assertIn("prepare", self.cli(False).lower())
        self.assertFalse(self.posts)

    def test_partial_release_missing_lock_or_version_is_rejected(self):
        for remaining in (LOCK, VERSION):
            with self.subTest(remaining=remaining):
                self.plan.update(files=[remaining], manifest={remaining: self.metadata(remaining)})
                self.assertIn("prepare", self.cli(False).lower())
                self.assertFalse(self.posts)

    def test_reject_unsafe_plan(self):
        for key, value in (("repository", "owner/repo"), ("branch", "feature"),
                           ("version", "1.1.0-rc"), ("version", "0.9.9"),
                           ("files", ["docs/agents/project.toml"]), ("files", ["../private"])):
            with self.subTest(key=key, value=value), patch.dict(self.plan, {key: value}):
                self.cli(False)
        self.assertFalse(self.posts)
