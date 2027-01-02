"""Install the working template into a staged project with no template access."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

if __package__:
    from .test_sync import CONFIG, LOCK, PROFILE, commit, git
else:
    from test_sync import CONFIG, LOCK, PROFILE, commit, git


ROOT = Path(__file__).resolve().parents[1]


class InstalledProjectTests(unittest.TestCase):
    def test_staged_installation_and_offline_checks(self):
        base = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        template, project = base / "template", base / "project"
        shutil.copytree(ROOT / "tools", template / "tools",
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        git(template, "init", "-q")
        commit(template)
        for name in (PROFILE, ".gitignore", ".gitattributes", ".claude/settings.json",
                     ".agents/plugins/project/plugin.json", "docs/agents/project.md",
                     "docs/claude-setup.md", "docs/codex-setup.md", "docs/antigravity-setup.md",
                     "docs/provenance.md", "docs/notices/smartsmash.txt"):
            (project / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, project / name)
        (project / "README.md").write_text("# Service\n\n## Check the configuration\n", encoding="utf-8")
        guide = project / "AGENTS.md"
        guide.write_bytes(b"# Service\n\n## Repository map\n\n## Checks\n\n"
                          b"<!-- shared-agents:start -->\n<!-- shared-agents:end -->\n\n"
                          b"## Git and scope\n\nKeep changes local.\n")
        git(project, "init", "-q")
        commit(project)

        def run(*args, error=None):
            result = subprocess.run([sys.executable, "-B", *args], cwd=project, capture_output=True,
                                    encoding="utf-8", errors="replace")
            output = result.stdout + result.stderr
            if error is None:
                self.assertEqual(result.returncode, 0, output)
            else:
                self.assertNotEqual(result.returncode, 0, output)
                self.assertIn(error, output)

        run(template / CONFIG / "sync.py", "--apply", project)
        git(project, "add", ".")
        self.assertIn(LOCK, git(project, "ls-files").splitlines())
        self.assertTrue(guide.read_bytes().endswith(b"Keep changes local.\n"))
        self.assertFalse((project / CONFIG / "targets.toml").exists())
        self.assertFalse((project / "tools/test_installed_project.py").exists())
        self.assertEqual({p.name for p in (project / CONFIG / "skills").glob("*.md")},
                         {"explain.md", "implement.md", "orchestrate.md", "review.md", "test.md"})
        self.assertEqual({p.name for p in (project / ".codex/agents").glob("*.toml")}, {"developer.toml"})
        self.assertEqual({p.name for p in (project / ".codex/read-only").glob("*.toml")},
                         {"reviewer.toml", "tester.toml"})
        verify = CONFIG + "/verify.py"
        run(CONFIG + "/generate.py", "--check")
        run("tools/check_agents.py")
        run(verify)
        if os.environ.get("AGENT_CONFIG_INSTALLED_SMOKE_ONLY") == "1":
            run("tools/test_check_agents.py", "AgentChecks.test_shared_setup")
        else:
            run("-m", "unittest", "discover", "-s", "tools", "-p", "test_*.py")

        reference = project / "docs/agents/testing.md"
        original = reference.read_bytes()
        reference.write_bytes(original + b"\nDrift\n")
        run(verify, error="testing.md")
        reference.write_bytes(original)
        run(verify)
        with (project / "docs/provenance.md").open("a", encoding="utf-8") as file:
            file.write("\n[Invalid](missing.md)\n")
        run("tools/check_agents.py", error="missing.md")
        with (project / verify).open("a", encoding="utf-8") as file:
            file.write("\n# drift\n")
        run(verify, error="Shared tooling differs")
        (project / LOCK).unlink()
        run(verify, error="template.lock.toml")
