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

    def test_compare_offers_each_project_and_all(self):
        text = (WORKFLOWS / "compare-projects.yml").read_text(encoding="utf-8")
        options = text.split("options:", 1)[1].split("\n\n", 1)[0].split()
        for project in ("all", "both", "SmartFlow-Sandbox", "SmartSmash", "SmartScene"):
            self.assertIn(project, options)
        self.assertIn("(inputs.project == 'all' || inputs.project == 'both')", text)
