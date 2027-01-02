from pathlib import Path
import unittest


WORKFLOWS = Path(__file__).resolve().parents[1] / ".github/workflows"


class PrivateTargetTests(unittest.TestCase):
    def test_smartscene_checkout_uses_only_repository_read_access(self):
        for workflow in ("compare-projects.yml", "distribute-release.yml"):
            with self.subTest(workflow=workflow):
                text = (WORKFLOWS / workflow).read_text(encoding="utf-8")
                steps = text.split("\n      - ")[1:]
                reader = next((step for step in steps if "id: scene_read" in step), "")
                self.assertIn("actions/create-github-app-token@", reader)
                self.assertIn("SmartScene", reader)
                self.assertIn("repositories: SmartScene", reader)
                self.assertIn("permission-contents: read", reader)
                self.assertNotIn(": write", reader)
                checkout = next(step for step in steps if "steps.scene_read.outputs.token" in step)
                self.assertIn("actions/checkout@", checkout)
                self.assertIn("persist-credentials: false", checkout)
                self.assertLess(steps.index(reader), steps.index(checkout))

    def test_release_write_token_remains_separate_from_preview(self):
        text = (WORKFLOWS / "distribute-release.yml").read_text(encoding="utf-8")
        self.assertIn("matrix.name == 'SmartScene'", text)
        self.assertIn("if: steps.plan.outputs.publish == 'true'", text)
        self.assertLess(text.index("id: scene_read"), text.index("id: plan"))
        self.assertLess(text.index("id: plan"), text.index("permission-contents: write"))

    def test_private_publication_suppresses_pull_urls_and_errors(self):
        text = (WORKFLOWS / "distribute-release.yml").read_text(encoding="utf-8")
        step = text.split("\n      - name: Open or reuse the update PR\n", 1)[1]
        self.assertIn("PROJECT: ${{ matrix.name }}", step)
        self.assertIn('if [[ "${PROJECT,,}" == smartscene ]]; then', step)
        self.assertIn("if ! publish >/dev/null 2>&1; then", step)
        self.assertIn('echo "::error::Private project publication failed.', step)
        self.assertIn('else\n            publish | tee -a "$GITHUB_STEP_SUMMARY"', step)

    def test_smartscene_diagnostics_are_private_regardless_of_registry_casing(self):
        expected = {"compare-projects.yml": 1, "distribute-release.yml": 2}
        for workflow, guards in expected.items():
            with self.subTest(workflow=workflow):
                text = (WORKFLOWS / workflow).read_text(encoding="utf-8")
                self.assertEqual(text.count('if [[ "${PROJECT,,}" == smartscene ]]; then'), guards)

    def test_compare_uses_selected_registry_and_same_revision_for_sync(self):
        text = (WORKFLOWS / "compare-projects.yml").read_text(encoding="utf-8")
        self.assertIn("distribute.py compare-targets", text)
        self.assertIn('git show "$commit:tools/agent_config/targets.toml"', text)
        self.assertIn("git merge-base --is-ancestor", text)
        self.assertIn("matrix: ${{ fromJSON(needs.select.outputs.matrix) }}", text)
        self.assertIn("ref: ${{ needs.select.outputs.commit }}", text)
        self.assertIn("repository: ${{ matrix.repository }}", text)
        self.assertNotIn("options:", text)
        self.assertIn("sync.py --check project >/dev/null 2>&1", text)
