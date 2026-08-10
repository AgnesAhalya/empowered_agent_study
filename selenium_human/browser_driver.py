"""
Selenium wrapper for the Soft-Empower coding-study frontend.

This file keeps all browser-specific code separate from the LLM logic.
"""

from __future__ import annotations

import json
import time
from typing import Any, Dict, List, Optional

from selenium import webdriver
from selenium.common.exceptions import TimeoutException
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait
from webdriver_manager.chrome import ChromeDriverManager


GET_CODE_JS = """
if (typeof getCode === 'function') {
  return getCode();
}
if (window.monaco && monaco.editor && monaco.editor.getModels().length > 0) {
  return monaco.editor.getModels()[0].getValue();
}
const textarea = document.querySelector('textarea');
return textarea ? textarea.value : '';
"""


SET_CODE_JS = """
const newCode = arguments[0];

if (typeof setCode === 'function') {
  setCode(newCode);
  return true;
}

if (window.monaco && monaco.editor && monaco.editor.getModels().length > 0) {
  monaco.editor.getModels()[0].setValue(newCode);
  return true;
}

const textarea = document.querySelector('textarea');

if (textarea) {
  textarea.value = newCode;
  textarea.dispatchEvent(new Event('input', { bubbles: true }));
  return true;
}

return false;
"""


class StudyBrowser:
    def __init__(
        self,
        url: str,
        browser: str = "chrome",
        headless: bool = False,
        wait_seconds: int = 30,
    ):
        self.url = url
        self.browser = browser.lower()
        self.headless = headless
        self.wait_seconds = wait_seconds

        self.driver = self._make_driver()
        self.wait = WebDriverWait(self.driver, wait_seconds)

    def _make_driver(self):
        if self.browser != "chrome":
            raise ValueError("Only Chrome is currently configured for this runner.")

        options = webdriver.ChromeOptions()
        options.add_argument("--window-size=1440,1000")

        if self.headless:
            options.add_argument("--headless=new")
            options.add_argument("--disable-gpu")

        service = ChromeService(ChromeDriverManager().install())
        return webdriver.Chrome(service=service, options=options)

    def open(self) -> None:
        self.driver.get(self.url)
        self.wait_for_app_ready()

    def close(self) -> None:
        self.driver.quit()

    def wait_for_app_ready(self) -> None:
        self.wait.until(EC.presence_of_element_located((By.ID, "participantId")))
        self.wait.until(EC.presence_of_element_located((By.ID, "method")))
        self.wait.until(EC.presence_of_element_located((By.ID, "problemTitle")))
        self.wait.until(EC.presence_of_element_located((By.ID, "problemSelect")))

        self.wait.until(
            lambda d: d.execute_script("return document.readyState") == "complete"
        )

        self.wait.until(lambda d: self._editor_is_ready())

        self.wait.until(
            lambda d: self.text("problemTitle")
            and self.text("problemTitle") != "Loading..."
        )

        self.wait.until(
            lambda d: len(
                d.find_element(By.ID, "problemSelect").find_elements(
                    By.TAG_NAME, "option"
                )
            )
            > 0
        )

    def _editor_is_ready(self) -> bool:
        try:
            return bool(
                self.driver.execute_script(
                    """
                    return (typeof getCode === 'function') ||
                      Boolean(window.monaco && monaco.editor && monaco.editor.getModels().length > 0);
                    """
                )
            )
        except Exception:
            return False

    def configure(self, participant_id: str) -> None:
        """Configure a fresh simulated participant session."""
        configured = self.driver.execute_script(
            """
            const participantId = arguments[0];

            const participant = document.getElementById("participantId");
            const method = document.getElementById("method");

            if (!participant) {
              return { ok: false, reason: "participantId not found" };
            }

            if (!method) {
              return { ok: false, reason: "method not found" };
            }

            localStorage.clear();

            participant.disabled = false;
            participant.value = participantId;
            participant.dispatchEvent(new Event("input", { bubbles: true }));
            participant.dispatchEvent(new Event("change", { bubbles: true }));

            return {
              ok: true,
              localStorageCleared: localStorage.length === 0,
              participantValue: participant.value,
              methodValue: method.value,
              methodTag: method.tagName
            };
            """,
            participant_id,
        )

        if not configured or not configured.get("ok"):
            raise RuntimeError(f"Could not configure page: {configured}")
        if not configured.get("localStorageCleared"):
            raise RuntimeError("Could not clear localStorage before the LLM run")

        self.wait.until(lambda d: self.value("participantId") == participant_id)
        self.wait.until(
            lambda d: self.value("method")
            in {"normal_selector", "empowered_selector"}
        )

        time.sleep(0.3)

    def text(self, element_id: str) -> str:
        try:
            return self.driver.find_element(By.ID, element_id).text.strip()
        except Exception:
            return ""

    def value(self, element_id: str) -> str:
        try:
            return self.driver.find_element(By.ID, element_id).get_attribute("value") or ""
        except Exception:
            return ""

    def get_problem_ids(self) -> List[str]:
        all_problem_ids = self.driver.execute_script(
            """
            return typeof window.getAllProblemIds === "function"
              ? window.getAllProblemIds()
              : [];
            """
        )
        if all_problem_ids:
            return [str(problem_id) for problem_id in all_problem_ids]

        self.wait.until(
            lambda d: len(
                d.find_element(By.ID, "problemSelect").find_elements(
                    By.TAG_NAME, "option"
                )
            )
            > 0
        )

        select = self.driver.find_element(By.ID, "problemSelect")
        options = select.find_elements(By.TAG_NAME, "option")

        ids: List[str] = []

        for option in options:
            value = option.get_attribute("value")

            if value:
                ids.append(value)

        return ids

    def get_current_problem_id(self) -> str:
        """
        Return the currently selected problem id from the dropdown.
        """
        return self.driver.find_element(By.ID, "problemSelect").get_attribute("value") or ""

    def set_condition(self, method: str) -> None:
        """Apply the runner's internal block condition to all page requests."""
        if method not in {"normal_selector", "empowered_selector"}:
            raise ValueError(f"Unknown assistant condition: {method}")

        applied = self.driver.execute_script(
            """
            const methodValue = arguments[0];
            window.__llmForcedMethod = methodValue;

            if (typeof window.setLlmRunCondition === "function") {
              window.setLlmRunCondition(methodValue);
            } else {
              // Compatibility for a page loaded from an older cached app.js.
              window.getMethod = function () {
                const input = document.getElementById("method");
                if (input) input.value = window.__llmForcedMethod;
                return window.__llmForcedMethod;
              };
            }

            const input = document.getElementById("method");
            if (input) input.value = methodValue;
            return typeof getMethod === "function"
              ? getMethod() === methodValue
              : Boolean(input && input.value === methodValue);
            """,
            method,
        )
        if not applied:
            raise RuntimeError(f"Could not apply assistant condition: {method}")
        self.wait.until(lambda d: self.value("method") == method)

    def select_problem(self, problem_id: str) -> None:
        """
        Select a problem by id, even if the option is temporarily disabled.

        Selenium's normal select_by_value() fails on disabled options.
        This version unlocks the options in the DOM, sets the dropdown value,
        fires frontend events, and calls setCurrentProblemById() if available.
        """
        self.wait.until(
            lambda d: len(
                d.find_element(By.ID, "problemSelect").find_elements(
                    By.TAG_NAME, "option"
                )
            )
            > 0
        )

        available = self.get_problem_ids()

        if problem_id not in available:
            raise ValueError(
                f"Problem id not found in UI: {problem_id}. Available: {available}"
            )

        changed = self.driver.execute_script(
            """
            const problemId = arguments[0];
            const select = document.getElementById("problemSelect");

            if (!select) {
              return {
                ok: false,
                reason: "problemSelect not found"
              };
            }

            let options = Array.from(select.options || []);
            let target = options.find(option => option.value === problemId);

            const title = document.getElementById("problemTitle");
            if (title) title.textContent = "Loading...";

            if (
              !target &&
              typeof window.setLlmProblemForRecovery === "function" &&
              window.setLlmProblemForRecovery(problemId)
            ) {
              return {
                ok: true,
                selectedValue: problemId,
                problemId: problemId
              };
            }

            if (!target) {
              // Fallback for a server still serving an older cached app.js.
              // Top-level `let` bindings are accessible to this script even
              // though they are not properties on `window`.
              try {
                const allIds = typeof getAllProblemIds === "function"
                  ? getAllProblemIds()
                  : (typeof PROBLEM_IDS !== "undefined" ? [...PROBLEM_IDS] : []);
                const targetIndex = allIds.indexOf(problemId);

                if (
                  targetIndex >= 0 &&
                  typeof completedSurveys !== "undefined" &&
                  typeof currentProblemIndex !== "undefined" &&
                  typeof updateProblemControls === "function" &&
                  typeof loadProblem === "function"
                ) {
                  completedSurveys.first_half =
                    targetIndex >= Math.floor(allIds.length / 2);
                  currentProblemIndex = targetIndex;
                  updateProblemControls();
                  loadProblem();
                  return {
                    ok: true,
                    selectedValue: problemId,
                    problemId: problemId,
                    recoveredWithFallback: true
                  };
                }
              } catch (recoveryError) {
                return {
                  ok: false,
                  reason: "problem recovery failed",
                  error: String(recoveryError),
                  available: options.map(option => option.value)
                };
              }

              return {
                ok: false,
                reason: "target option not found",
                available: options.map(option => option.value)
              };
            }

            options.forEach(option => {
              option.disabled = false;
            });

            select.disabled = false;
            target.disabled = false;

            select.value = problemId;

            select.dispatchEvent(new Event("input", { bubbles: true }));
            select.dispatchEvent(new Event("change", { bubbles: true }));

            if (typeof setCurrentProblemById === "function") {
              setCurrentProblemById(problemId);
            }

            return {
              ok: true,
              selectedValue: select.value,
              problemId: problemId
            };
            """,
            problem_id,
        )

        if not changed or not changed.get("ok"):
            raise RuntimeError(f"Could not select problem {problem_id}: {changed}")

        self.wait.until(
            lambda d: d.find_element(By.ID, "problemSelect").get_attribute("value")
            == problem_id
        )

        self.wait.until(
            lambda d: self.text("problemTitle")
            and self.text("problemTitle") != "Loading..."
        )

        time.sleep(0.8)

    def get_code(self) -> str:
        return self.driver.execute_script(GET_CODE_JS) or ""

    def set_code(self, code: str) -> None:
        ok = self.driver.execute_script(SET_CODE_JS, code)

        if not ok:
            raise RuntimeError("Could not set code in Monaco editor.")

        time.sleep(0.2)

    def reset_code(self) -> None:
        self._click_button("Reset Code")
        time.sleep(0.3)

    def ask_helper(self) -> str:
        self._click_button("Ask Helper")

        # The backend permits an OpenRouter request to run for 60 seconds.
        # Keep the browser wait longer so Selenium does not fail while a valid
        # provider request is still pending.
        helper_wait = WebDriverWait(
            self.driver,
            max(self.wait_seconds, 75),
        )
        try:
            helper_wait.until(
                lambda d: self.driver.execute_script(
                    """
                    const element = document.getElementById('helperResponse');
                    if (!element) return false;
                    const state = element.dataset.requestState || '';
                    const text = (element.textContent || '').trim();
                    return state === 'complete' ||
                      (text && !text.toLowerCase().startsWith('thinking'));
                    """
                )
            )
        except TimeoutException as exc:
            current_text = self.text("helperResponse")
            raise RuntimeError(
                "Helper request timed out after 75 seconds. "
                f"Last page message: {current_text or '<empty>'}. "
                "Check the FastAPI/OpenRouter logs and account limits."
            ) from exc

        message = self.text("helperResponse")
        outcome = self.driver.execute_script(
            """
            const element = document.getElementById('helperResponse');
            return element ? (element.dataset.requestOutcome || '') : '';
            """
        )
        if outcome == "error":
            raise RuntimeError(f"Helper request failed: {message or 'unknown frontend error'}")
        return message

    def raw_helper_response(self) -> str:
        """Read the provider response retained for researcher-side auditing."""
        return self.driver.execute_script(
            """
            return typeof lastRawHelperResponse === 'string'
              ? lastRawHelperResponse
              : '';
            """
        ) or ""

    def run_tests(self) -> Dict[str, Any]:
        self.driver.execute_script(
            "document.getElementById('testResults').textContent = '';"
        )

        self._click_button("Run Tests")

        self.wait.until(lambda d: self.text("testResults"))

        raw = self.text("testResults")

        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return {
                "passed": False,
                "error": "Could not parse test output",
                "raw": raw,
            }

    def next_problem(self) -> bool:
        current = self.get_current_problem_id()

        try:
            self._click_button("Next Problem")
            self.wait.until(lambda d: self.get_current_problem_id() != current)
            return True
        except TimeoutException:
            return False

    def read_state(self) -> Dict[str, Any]:
        test_text = self.text("testResults")
        parsed_tests: Optional[Dict[str, Any]] = None

        if test_text:
            try:
                parsed_tests = json.loads(test_text)
            except json.JSONDecodeError:
                parsed_tests = {"raw": test_text}

        return {
            "participant_id": self.value("participantId"),
            "method": self.value("method"),
            "problem_id": self.get_current_problem_id(),
            "problem_title": self.text("problemTitle"),
            "problem_description": self.text("problemDescription"),
            "current_code": self.get_code(),
            "helper_response": self.text("helperResponse"),
            # This value is intentionally hidden from the simulated participant.
            # Read the researcher-side JavaScript state because Selenium's
            # element.text returns an empty string for display:none elements.
            "selected_option": self.driver.execute_script(
                """
                return typeof lastSelectedOption === 'string'
                  ? lastSelectedOption
                  : '';
                """
            ) or "",
            "selection_uncertainty": self.driver.execute_script(
                """
                return typeof lastSelectionUncertainty === 'number'
                  ? lastSelectionUncertainty
                  : null;
                """
            ),
            "learning_support": self.driver.execute_script(
                """
                return typeof lastLearningSupport === 'number'
                  ? lastLearningSupport
                  : null;
                """
            ),
            "stats": self.text("metricsBox"),
            "test_results": parsed_tests,
            "assistant_model": self.driver.execute_script(
                "return typeof activeModel !== 'undefined' ? activeModel : null;"
            ),
        }

    def tests_passed(self) -> bool:
        state = self.read_state()
        results = state.get("test_results")

        return bool(isinstance(results, dict) and results.get("passed") is True)

    def _click_button(self, visible_text: str) -> None:
        xpath = f"//button[contains(normalize-space(.), {json.dumps(visible_text)})]"
        button = self.wait.until(EC.element_to_be_clickable((By.XPATH, xpath)))
        button.click()
