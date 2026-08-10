import ast
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from app.api.routes import EXPERIMENT_REVISION
from app.assistants.openrouter_client import call_openrouter, parse_model_choice
from app.core.prompts import EMPOWERED_SELECTOR_PROMPT, NORMAL_SELECTOR_PROMPT
from app.main import app
from app.models.schemas import CompletionRequest
from app.scripts.analyze_success_runs import response_self_estimates


PROJECT_ROOT = Path(__file__).resolve().parents[1]
RUNNER_PATH = PROJECT_ROOT / "selenium_human" / "run_llm_human_experiment.py"
FRONTEND_PATH = PROJECT_ROOT / "frontend" / "app.js"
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
    def test_conditions_consider_test_results(self) -> None:
        for prompt in (NORMAL_SELECTOR_PROMPT, EMPOWERED_SELECTOR_PROMPT):
            normalized = prompt.lower()
            self.assertIn("test results", normalized)

    def test_both_conditions_expose_the_same_options(self) -> None:
        for option in VALID_OPTIONS:
            self.assertIn(option, NORMAL_SELECTOR_PROMPT)
            self.assertIn(option, EMPOWERED_SELECTOR_PROMPT)

    def test_completion_request_accepts_test_results(self) -> None:
        request = CompletionRequest(
            prefix="def solve():\n    pass",
            test_results='{"passed": false}',
        )
        self.assertEqual(request.test_results, '{"passed": false}')

    def test_frontend_sends_test_results(self) -> None:
        frontend_source = FRONTEND_PATH.read_text(encoding="utf-8")
        self.assertIn("test_results:", frontend_source)
        self.assertIn("latestTestResults || null", frontend_source)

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

    def test_request_repeats_required_json_format(self) -> None:
        constants = call_openrouter.__code__.co_consts
        source_text = "\n".join(value for value in constants if isinstance(value, str))
        self.assertIn('"selected_option": ""', source_text)
        self.assertIn('"content": "the actual helper response"', source_text)
        self.assertIn('"selection_uncertainty": 0', source_text)
        self.assertIn('"learning_support": 0', source_text)

    def test_parser_preserves_valid_self_estimates(self) -> None:
        parsed = parse_model_choice(
            '{"selected_option":"code_suggestion",'
            '"content":"useful response",'
            '"selection_uncertainty":27.5,'
            '"learning_support":84}'
        )
        self.assertEqual(parsed["selection_uncertainty"], 27.5)
        self.assertEqual(parsed["learning_support"], 84.0)

    def test_parser_rejects_out_of_range_self_estimates(self) -> None:
        parsed = parse_model_choice(
            '{"selected_option":"code_suggestion",'
            '"content":"useful response",'
            '"selection_uncertainty":-1,'
            '"learning_support":101}'
        )
        self.assertIsNone(parsed["selection_uncertainty"])
        self.assertIsNone(parsed["learning_support"])

    def test_analysis_recovers_self_estimates_from_history_and_raw_json(self) -> None:
        row = {
            "action_history": [
                {
                    "action": "ask_helper",
                    "selection_uncertainty": 20,
                    "learning_support": 70,
                },
                {
                    "action": "ask_helper",
                    "raw_helper_response": (
                        '{"selection_uncertainty":40,"learning_support":90}'
                    ),
                },
            ]
        }
        values = response_self_estimates(row)
        self.assertEqual(values["selection_uncertainty"], [20.0, 40.0])
        self.assertEqual(values["learning_support"], [70.0, 90.0])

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
