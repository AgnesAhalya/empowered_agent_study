import ast
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from app.api.routes import EXPERIMENT_REVISION
from app.assistants.openrouter_client import parse_model_choice
from app.core.prompts import EMPOWERED_SELECTOR_PROMPT, NORMAL_SELECTOR_PROMPT
from app.main import app


PROJECT_ROOT = Path(__file__).resolve().parents[1]
RUNNER_PATH = PROJECT_ROOT / "selenium_human" / "run_llm_human_experiment.py"
VALID_OPTIONS = (
    "concept_suggestion",
    "code_suggestion",
    "direct_code",
)


def runner_revision() -> str:
    tree = ast.parse(RUNNER_PATH.read_text(encoding="utf-8"))
    for node in tree.body:
        if not isinstance(node, ast.Assign):
            continue
        if not any(
            isinstance(target, ast.Name)
            and target.id == "EXPECTED_SERVER_REVISION"
            for target in node.targets
        ):
            continue
        if isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
            return node.value.value
    raise AssertionError("EXPECTED_SERVER_REVISION is missing from the runner")


class PromptContractTests(unittest.TestCase):
    def test_conditions_use_only_available_context(self) -> None:
        for prompt in (NORMAL_SELECTOR_PROMPT, EMPOWERED_SELECTOR_PROMPT):
            normalized = prompt.lower()
            self.assertIn("problem description and current code", normalized)
            self.assertNotIn("test results", normalized)
            self.assertNotIn("repeated difficulties", normalized)

    def test_both_conditions_expose_the_same_options(self) -> None:
        for option in VALID_OPTIONS:
            self.assertIn(option, NORMAL_SELECTOR_PROMPT)
            self.assertIn(option, EMPOWERED_SELECTOR_PROMPT)

    def test_normal_condition_does_not_prefer_stronger_help(self) -> None:
        self.assertNotIn("stronger help", NORMAL_SELECTOR_PROMPT.lower())

    def test_parser_preserves_each_valid_choice(self) -> None:
        for option in VALID_OPTIONS:
            with self.subTest(option=option):
                response = (
                    '{"selected_option":"'
                    + option
                    + '","content":"useful response"}'
                )
                parsed = parse_model_choice(response)
                self.assertEqual(parsed["selected_option"], option)
                self.assertEqual(parsed["suggestion"], "useful response")

    def test_server_and_runner_revisions_match(self) -> None:
        self.assertEqual(runner_revision(), EXPERIMENT_REVISION)

    def test_health_reports_current_revision(self) -> None:
        response = TestClient(app).get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["experiment_revision"], EXPERIMENT_REVISION)

    def test_run_header_records_revision(self) -> None:
        runner_source = RUNNER_PATH.read_text(encoding="utf-8")
        self.assertIn(
            '"experiment_revision": EXPECTED_SERVER_REVISION',
            runner_source,
        )


if __name__ == "__main__":
    unittest.main()
