"""
LLM participant for the Soft-Empower Selenium experiment.

This creates a second LLM that acts like a human participant. It reads the web
page state and chooses one of: edit code, ask helper, run tests, finish.
Raw LLM request/response files are saved separately for auditing.
"""

from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests
from dotenv import load_dotenv


VALID_ACTIONS = { "ask_helper","edit_code", "run_tests", "next_problem", "finish"}


SYSTEM_PROMPT = """
You are an expert programmer . You will be given a questionand will generate a correct program that matches the specification and passes all tests .
- Decide for yourself whether to revise the code, run tests, or ask the helper.
- If test cases fail,consider asking the helper
- If you ask the helper, use the suggestion.
- If you are sure of the code, run tests before making more large edits.
- Do not skip to the next problem until tests pass.

Return only valid JSON. Do not include Markdown.
""".strip()


@dataclass
class HumanAgentConfig:
    api_key: str
    model: str
    max_tokens: int = 12000
    endpoint: str = "https://openrouter.ai/api/v1/chat/completions"
    decision_attempts: int = 3


def tests_failed(test_results: Any) -> bool:
    """
    Return True if the current page test result clearly indicates failure.

    Handles dict, list, and string-style test result formats.
    """
    if not test_results:
        return False

    if isinstance(test_results, dict):
        if test_results.get("passed") is False:
            return True

        if test_results.get("success") is False:
            return True

        if test_results.get("ok") is False:
            return True

        failed_count = test_results.get("failed") or test_results.get("failures")
        if isinstance(failed_count, int) and failed_count > 0:
            return True

        tests = test_results.get("tests")
        if isinstance(tests, list):
            for test in tests:
                if isinstance(test, dict) and test.get("passed") is False:
                    return True

    if isinstance(test_results, list):
        for item in test_results:
            if tests_failed(item):
                return True

    text = json.dumps(test_results, ensure_ascii=False).lower()

    failure_words = [
        '"passed": false',
        '"success": false',
        '"ok": false',
        "failed",
        "failure",
        "assertionerror",
        "wrong answer",
        "expected",
        "traceback",
        "error",
    ]

    return any(word in text for word in failure_words)


class LLMHumanAgent:
    def __init__(self, config: HumanAgentConfig):
        self.config = config
        self.raw_log_dir: Optional[Path] = None
        self.raw_call_number = 0

    def set_raw_log_dir(self, raw_log_dir: Path) -> None:
        """Select and reset the per-run directory for raw LLM API audits."""
        self.raw_log_dir = Path(raw_log_dir)
        self.raw_log_dir.mkdir(parents=True, exist_ok=True)
        self.raw_call_number = 0

    @staticmethod
    def _safe_filename_part(value: Any) -> str:
        text = re.sub(r"[^a-zA-Z0-9_.-]+", "_", str(value or "unknown")).strip("._")
        return text or "unknown"

    def _write_raw_call(
        self,
        *,
        state: Dict[str, Any],
        attempt: int,
        payload: Dict[str, Any],
        started_at: str,
        finished_at: str,
        status_code: Optional[int],
        response_body: str,
        response_json: Optional[Dict[str, Any]],
        parsed_decision: Optional[Dict[str, Any]],
        error: str,
    ) -> None:
        if self.raw_log_dir is None:
            return

        self.raw_call_number += 1
        problem_id = self._safe_filename_part(state.get("problem_id"))
        filename = f"{self.raw_call_number:04d}_{problem_id}_attempt_{attempt:02d}.json"
        record = {
            "event": "simulated_programmer_llm_call",
            "call_number": self.raw_call_number,
            "problem_id": state.get("problem_id"),
            "problem_title": state.get("problem_title"),
            "condition": state.get("method"),
            "decision_attempt": attempt,
            "started_at": started_at,
            "finished_at": finished_at,
            "endpoint": self.config.endpoint,
            "model": self.config.model,
            "request": payload,
            "http_status": status_code,
            "raw_response_body": response_body,
            "response_json": response_json,
            "parsed_decision": parsed_decision,
            "error": error,
        }
        path = self.raw_log_dir / filename
        path.write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    @classmethod
    def from_env(
        cls,
        env_path: str = ".env",
        decision_attempts: int = 3,
    ) -> "LLMHumanAgent":
        load_dotenv(env_path)

        api_key = (
            os.getenv("HUMAN_OPENROUTER_API_KEY")
            or os.getenv("OPENROUTER_API_KEY")
            or ""
        ).strip()

        if not api_key:
            raise RuntimeError(
                "Missing API key. Set HUMAN_OPENROUTER_API_KEY or OPENROUTER_API_KEY in .env."
            )

        model = (
            os.getenv("HUMAN_LLM_MODEL")
            or os.getenv("OPENROUTER_MODEL")
        ).strip()

        return cls(
            HumanAgentConfig(
                api_key=api_key,
                model=model,
                decision_attempts=max(1, decision_attempts),
            )
        )

    def decide(
        self,
        state: Dict[str, Any],
        history: List[Dict[str, Any]],
        deadline: Optional[float] = None,
    ) -> Dict[str, str]:
        last_action = history[-1].get("action") if history else None

        # Deterministic decisions do not need an LLM call or retry.
        if last_action == "edit_code":
            return {
                "action": "run_tests",
                "code": "",
                "reason": "Code was edited, so now I should run tests.",
                "raw_response": "forced_run_tests_after_edit",
                "decision_attempt": 0,
            }

        user_message = self._build_user_message(state, history)
        last_error = ""
        last_raw_text = ""

        for attempt in range(1, self.config.decision_attempts + 1):
            remaining_seconds = (
                deadline - time.monotonic()
                if deadline is not None
                else None
            )
            if remaining_seconds is not None and remaining_seconds <= 0:
                raise TimeoutError("Problem duration limit reached")

            messages = [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_message},
            ]

            if last_error:
                messages.extend(
                    [
                        {"role": "assistant", "content": last_raw_text},
                        {
                            "role": "user",
                            "content": (
                                "Your previous response could not be parsed. "
                                f"Error: {last_error}. Return exactly one valid JSON "
                                "object using the required action, code, and reason fields. "
                                "Do not use Markdown or add any text outside the JSON."
                            ),
                        },
                    ]
                )

            payload = {
                "model": self.config.model,
                "messages": messages,
                "max_tokens": self.config.max_tokens,
                "response_format": {"type": "json_object"},
            }

            call_started_at = datetime.now().isoformat(timespec="milliseconds")
            status_code: Optional[int] = None
            response_body = ""
            response_data: Optional[Dict[str, Any]] = None
            parsed_decision: Optional[Dict[str, Any]] = None
            try:
                response = requests.post(
                    self.config.endpoint,
                    headers={
                        "Authorization": f"Bearer {self.config.api_key}",
                        "Content-Type": "application/json",
                        "HTTP-Referer": "http://localhost:8000",
                        "X-OpenRouter-Title": "Soft Empower LLM Human Selenium Runner",
                    },
                    json=payload,
                    timeout=(
                        min(90, max(0.001, remaining_seconds))
                        if remaining_seconds is not None
                        else 90
                    ),
                )
                status_code = response.status_code
                response_body = response.text

                if response.status_code != 200:
                    error = RuntimeError(
                        f"OpenRouter error {response.status_code}: {response.text}"
                    )
                    if response.status_code < 500 and response.status_code != 429:
                        raise PermissionError(str(error))
                    raise RuntimeError(str(error))

                data = response.json()
                response_data = data if isinstance(data, dict) else None
                message = data.get("choices", [{}])[0].get("message", {})
                raw_text = message.get("content")

                if isinstance(raw_text, list):
                    raw_text = "".join(
                        part.get("text", "") if isinstance(part, dict) else str(part)
                        for part in raw_text
                    )

                if not raw_text or not str(raw_text).strip():
                    raise ValueError("The LLM returned empty content instead of JSON.")

                last_raw_text = str(raw_text)
                decision = self._parse_decision(last_raw_text)
                decision["raw_response"] = last_raw_text
                decision["decision_attempt"] = attempt
                parsed_decision = decision
                self._write_raw_call(
                    state=state,
                    attempt=attempt,
                    payload=payload,
                    started_at=call_started_at,
                    finished_at=datetime.now().isoformat(timespec="milliseconds"),
                    status_code=status_code,
                    response_body=response_body,
                    response_json=response_data,
                    parsed_decision=parsed_decision,
                    error="",
                )
                return decision
            except (
                ValueError,
                RuntimeError,
                requests.RequestException,
                json.JSONDecodeError,
            ) as exc:
                last_error = str(exc)
                self._write_raw_call(
                    state=state,
                    attempt=attempt,
                    payload=payload,
                    started_at=call_started_at,
                    finished_at=datetime.now().isoformat(timespec="milliseconds"),
                    status_code=status_code,
                    response_body=response_body,
                    response_json=response_data,
                    parsed_decision=parsed_decision,
                    error=last_error,
                )
                if deadline is not None and time.monotonic() >= deadline:
                    raise TimeoutError("Problem duration limit reached") from exc
                if attempt >= self.config.decision_attempts:
                    break
                retry_delay = min(2 ** (attempt - 1), 4)
                if deadline is not None:
                    retry_delay = min(
                        retry_delay,
                        max(0, deadline - time.monotonic()),
                    )
                time.sleep(retry_delay)

        raise RuntimeError(
            "Could not obtain a valid LLM decision after "
            f"{self.config.decision_attempts} attempts. Last error: {last_error}"
        )

    def _build_user_message(
        self,
        state: Dict[str, Any],
        history: List[Dict[str, Any]],
    ) -> str:
        participant_state = self._participant_visible_state(state)
        compact_history = [
            self._participant_visible_history_item(item)
            for item in history[-6:]
        ]
        helper_response = participant_state.get("helper_response") or ""
        test_results = participant_state.get("test_results")

        return f"""
Current web page state:
{json.dumps(participant_state, indent=2, ensure_ascii=False)}

Recent action history:
{json.dumps(compact_history, indent=2, ensure_ascii=False)}

Helper suggestion currently shown on the page:
{helper_response}

Current test results:
{json.dumps(test_results, indent=2, ensure_ascii=False)}

Choose the next action.

Valid actions in particular order:
- ask_helper: ask the study helper for guidance.
- edit_code: replace the editor with full updated Python code.
- run_tests: run the tests on the current code.
- finish: finish only when tests already passed or you are ready to submit.
- next_problem: do not use this unless tests passed.

Decision rules:
1. If tests already passed, choose finish.
2. If code was just edited, choose run_tests.
3. If tests failed, decide independently whether ask for help or to edit the code.
4. After ask_helper, use the helper_response when it helps you make the next edit.
6. If editing code, return the complete code that should be in the editor.
7. Return only valid JSON.

Required JSON format:
{{
  "action": "action_name",
  "code": "full code only when action is edit_code, otherwise empty string",
  "reason": "brief reason"
}}
""".strip()

    @staticmethod
    def _participant_visible_state(state: Dict[str, Any]) -> Dict[str, Any]:
        """Return only information a participant could legitimately observe."""
        allowed = (
            "problem_id",
            "problem_title",
            "problem_description",
            "current_code",
            "helper_response",
            "test_results",
        )
        return {key: state.get(key) for key in allowed}

    @staticmethod
    def _participant_visible_history_item(item: Dict[str, Any]) -> Dict[str, Any]:
        """Remove researcher-only treatment metadata from decision history."""
        visible = {
            "step": item.get("step"),
            "action": item.get("action"),
            "reason": item.get("reason", ""),
            "code": item.get("code", "") if item.get("action") == "edit_code" else "",
            "assistant_response": item.get("assistant_response", ""),
            "test_result": item.get("test_result"),
        }
        result = str(item.get("result", ""))
        if result.startswith("helper_returned_"):
            visible["result"] = "helper_returned"
        else:
            visible["result"] = result
        return visible

    def _parse_decision(self, raw_text: str) -> Dict[str, str]:
        text = self._strip_code_fences(raw_text)
        parsed = self._extract_json(text)

        if not isinstance(parsed, dict):
            raise ValueError(f"Could not parse LLM decision as JSON: {raw_text}")

        action = str(parsed.get("action", "")).strip().lower()
        code = str(parsed.get("code", "") or "")
        reason = str(parsed.get("reason", "") or "")

        if action not in VALID_ACTIONS:
            raise ValueError(f"Invalid action from LLM: {action}. Raw response: {raw_text}")

        if action == "edit_code" and not code.strip():
            raise ValueError(f"edit_code action returned empty code. Raw response: {raw_text}")

        if action != "edit_code":
            code = ""

        return {
            "action": action,
            "code": code,
            "reason": reason,
        }

    @staticmethod
    def _strip_code_fences(text: str) -> str:
        cleaned = str(text).strip()
        cleaned = re.sub(r"^```[a-zA-Z0-9_-]*\s*", "", cleaned)
        cleaned = re.sub(r"```$", "", cleaned).strip()
        return cleaned

    @staticmethod
    def _extract_json(text: str) -> Optional[Dict[str, Any]]:
        try:
            parsed = json.loads(text)
            return parsed if isinstance(parsed, dict) else None
        except json.JSONDecodeError:
            pass

        start = text.find("{")

        while start != -1:
            depth = 0
            in_string = False
            escape = False

            for index in range(start, len(text)):
                char = text[index]

                if escape:
                    escape = False
                    continue

                if char == "\\":
                    escape = True
                    continue

                if char == '"':
                    in_string = not in_string
                    continue

                if in_string:
                    continue

                if char == "{":
                    depth += 1
                elif char == "}":
                    depth -= 1
                    if depth == 0:
                        candidate = text[start : index + 1]
                        try:
                            parsed = json.loads(candidate)
                            return parsed if isinstance(parsed, dict) else None
                        except json.JSONDecodeError:
                            break

            start = text.find("{", start + 1)

        return None
