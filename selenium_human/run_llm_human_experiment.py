from __future__ import annotations

import argparse
import json
import random
import re
import time
import traceback
from urllib.error import HTTPError, URLError
from urllib.request import urlopen
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from browser_driver import StudyBrowser
from llm_human_agent import LLMHumanAgent


OPTION_KEYS = ["concept_suggestion", "code_suggestion", "direct_code"]
PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_EXPECTED_PROBLEM_COUNT = 10
EXPECTED_SERVER_REVISION = "20260811_empowered_self_estimates_v13"


def is_browser_disconnect(exc: Exception) -> bool:
    """Return True for Selenium errors caused by a closed Chrome session."""
    message = str(exc).lower()
    return any(
        marker in message
        for marker in (
            "invalid session id",
            "session deleted as the browser has closed",
            "not connected to devtools",
            "disconnected: not connected",
            "chrome not reachable",
        )
    )


def is_recoverable_problem_error(exc: Exception) -> bool:
    """Identify bounded-retry errors that do not invalidate study data."""
    if is_browser_disconnect(exc):
        return True

    message = str(exc).lower()
    return any(
        marker in message
        for marker in (
            "could not select problem",
            "target option not found",
            "problem recovery failed",
            "could not apply assistant condition",
            "condition assignment mismatch",
            "could not obtain a valid llm decision",
            "helper request failed",
            "timed out",
            "timeout",
        )
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="LLM-as-human Selenium runner")

    parser.add_argument("--url", default="http://localhost:8000/study")
    parser.add_argument("--participant", default="llm_pilot_001")
    parser.add_argument(
        "--runs",
        type=int,
        default=1,
        help="Number of independent runs (default: 1).",
    )

    parser.add_argument(
        "--problems",
        default="auto",
        help=(
            "auto/all uses every problem in study order. "
            "You can also pass comma-separated IDs, e.g. lcb_2849,lcb_2847."
        ),
    )
    parser.add_argument(
        "--expected-problems",
        type=int,
        default=DEFAULT_EXPECTED_PROBLEM_COUNT,
        help=(
            "Exact number of problems required for each run; must be a positive "
            "even number so the two conditions receive equal blocks (default: 10)."
        ),
    )

    parser.add_argument(
        "--decision-attempts",
        type=int,
        default=3,
        help="Maximum total attempts to obtain one valid LLM JSON decision (default: 3).",
    )
    parser.add_argument(
        "--problem-retries",
        type=int,
        default=1,
        help=(
            "Retries for recoverable browser-state or exhausted LLM-decision "
            "errors per problem (default: 1)."
        ),
    )
    parser.add_argument(
        "--duration-minutes",
        type=float,
        default=0,
        help=(
            "Total problem-solving minutes per run, divided evenly across the "
            "selected problems. A problem that exceeds its share is recorded as "
            "failed and the runner continues. 0 disables the time limit."
        ),
    )
    parser.add_argument("--browser", default="chrome", choices=["chrome", "firefox"])
    parser.add_argument("--headless", action="store_true")
    parser.add_argument("--env", default=".env", help="Path to .env containing OpenRouter keys")
    return parser.parse_args()


def with_llm_study_mode(url: str, run_id: str, block_order: str) -> str:
    parts = urlsplit(url)
    query = dict(parse_qsl(parts.query, keep_blank_values=True))
    query["study_mode"] = "llm"
    query["run_id"] = run_id
    query["block_order"] = block_order
    return urlunsplit(
        (parts.scheme, parts.netloc, parts.path, urlencode(query), parts.fragment)
    )


def verify_server_revision(study_url: str) -> None:
    """Fail before data collection when localhost serves stale experiment code."""
    parts = urlsplit(study_url)
    health_url = urlunsplit(
        (parts.scheme, parts.netloc, "/health", "", "")
    )
    try:
        with urlopen(health_url, timeout=5) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (OSError, HTTPError, URLError, json.JSONDecodeError) as exc:
        raise RuntimeError(
            f"Experiment backend is not ready at {health_url}. "
            "Restart it with `uvicorn app.main:app --reload`, wait for startup, "
            "and rerun the experiment."
        ) from exc

    actual = payload.get("experiment_revision") if isinstance(payload, dict) else None
    if actual != EXPECTED_SERVER_REVISION:
        raise RuntimeError(
            "The experiment backend is stale. "
            f"Expected revision {EXPECTED_SERVER_REVISION!r}, got {actual!r}. "
            "Stop every old uvicorn process and restart with "
            "`uvicorn app.main:app --reload`."
        )


def safe_filename_part(value: Any) -> str:
    text = str(value or "unknown").strip()
    text = re.sub(r"[^a-zA-Z0-9_.-]+", "_", text)
    return text.strip("_") or "unknown"


def generate_run_assignments(run_count: int) -> List[str]:
    """Create a randomized assignment list balanced between AB and BA."""
    rng = random.SystemRandom()
    assignments = ["AB", "BA"] * (run_count // 2)
    if run_count % 2:
        assignments.append(rng.choice(["AB", "BA"]))
    rng.shuffle(assignments)
    return assignments


def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def empty_option_counts() -> Dict[str, int]:
    return {key: 0 for key in OPTION_KEYS}


def canonical_option(value: Any) -> Optional[str]:
    """Normalize UI labels such as 'Code suggestion' into stable keys."""
    if not value:
        return None

    key = (
        str(value)
        .strip()
        .lower()
        .replace("_", " ")
        .replace("-", " ")
    )
    key = re.sub(r"[^a-z0-9\s.]", " ", key)
    key = re.sub(r"\s+", " ", key).strip()

    if (
        key == "1"
        or key.startswith("1 ")
        or "concept" in key
        or "hint" in key
        or "empower" in key
        or "general" in key
    ):
        return "concept_suggestion"

    if (
        key == "2"
        or key.startswith("2 ")
        or "code suggestion" in key
        or "code suggest" in key
        or "snippet" in key
        or key == "code"
    ):
        return "code_suggestion"

    if (
        key == "3"
        or key.startswith("3 ")
        or "direct code" in key
        or "full code" in key
        or "complete code" in key
        or ("direct" in key and "code" in key)
    ):
        return "direct_code"

    return None


def add_option_counts(target: Dict[str, int], source: Dict[str, Any]) -> None:
    for key in OPTION_KEYS:
        target[key] = int(target.get(key, 0)) + int(source.get(key, 0) or 0)


def summarize_conditions(summaries: List[Dict[str, Any]]) -> Dict[str, Any]:
    results: Dict[str, Any] = {}
    for method in ("normal_selector", "empowered_selector"):
        trials = [item for item in summaries if item.get("method") == method]
        option_counts = empty_option_counts()
        suggestion_characters = 0
        for trial in trials:
            add_option_counts(option_counts, trial.get("option_counts") or {})
            suggestion_characters += sum(
                int(action.get("assistant_response_length") or 0)
                for action in trial.get("action_history") or []
            )

        option_total = sum(option_counts.values())
        results[method] = {
            "trial_count": len(trials),
            "passed_trials": sum(1 for trial in trials if trial.get("passed")),
            "helper_requests": sum(int(trial.get("helper_requests") or 0) for trial in trials),
            "test_runs": sum(int(trial.get("test_runs") or 0) for trial in trials),
            "steps_used": sum(int(trial.get("steps_used") or 0) for trial in trials),
            "option_counts": option_counts,
            "option_percentages": {
                key: round((value / option_total) * 100, 2) if option_total else 0
                for key, value in option_counts.items()
            },
            "suggestion_characters": suggestion_characters,
        }
    return results


def write_jsonl(path: Path, item: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(item, ensure_ascii=False) + "\n")


def choose_problem_ids(
    requested: str,
    available: List[str],
) -> List[str]:
    requested_clean = (requested or "auto").strip()

    if not available:
        raise ValueError("No problem IDs found in UI.")

    if requested_clean.lower() in {"auto", "all", "*"}:
        selected = list(available)
    else:
        wanted = [item.strip() for item in requested_clean.split(",") if item.strip()]
        selected = [problem_id for problem_id in wanted if problem_id in available]
        missing = [problem_id for problem_id in wanted if problem_id not in available]

        if missing:
            print(f"Warning: requested problem IDs not found in UI: {missing}")
            print(f"Available problem IDs from UI: {available}")

        if not selected:
            print("No requested IDs were available, so falling back to all UI problems.")
            selected = list(available)

    return selected


def is_passed_from_result(result: Any) -> bool:
    return bool(isinstance(result, dict) and result.get("passed") is True)


def summarize_final_state(state: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "problem_id": state.get("problem_id"),
        "problem_title": state.get("problem_title"),
        "selected_option": state.get("selected_option"),
        "selection_uncertainty": state.get("selection_uncertainty"),
        "learning_support": state.get("learning_support"),
        "test_results": state.get("test_results"),
        "helper_response": state.get("helper_response"),
        "final_code": state.get("current_code"),
    }


def run_problem(
    ui: StudyBrowser,
    agent: LLMHumanAgent,
    participant_id: str,
    problem_id: str,
    problem_index: int,
    total_problems: int,
    reset: bool,
    deadline: Optional[float] = None,
) -> Dict[str, Any]:
    started_at = now_iso()

    ui.select_problem(problem_id)
    method = ui.read_state().get("method") or "normal_selector"

    if reset:
        ui.reset_code()

    history: List[Dict[str, Any]] = []

    action_counts: Dict[str, int] = {
        "edit_code": 0,
        "ask_helper": 0,
        "run_tests": 0,
        "next_problem_blocked": 0,
        "finish_blocked": 0,
        "errors": 0,
    }

    option_counts = empty_option_counts()

    helper_requests = 0
    test_runs = 0
    last_error = ""
    passed = False
    problem_title = ""
    stopped_reason = ""

    print(f"\nProblem {problem_index}/{total_problems}: {problem_id}")

    step = 0
    while True:
        step += 1
        if deadline is not None and time.monotonic() >= deadline:
            stopped_reason = "duration_limit_reached"
            break

        state = ui.read_state()
        problem_title = state.get("problem_title") or problem_title

        if ui.tests_passed():
            passed = True
            break

        try:
            decision = agent.decide(state, history, deadline=deadline)
        except TimeoutError:
            stopped_reason = "duration_limit_reached"
            break

        if deadline is not None and time.monotonic() >= deadline:
            stopped_reason = "duration_limit_reached"
            break

        action = decision["action"]
        result_summary = ""
        selected_option = ""
        selection_uncertainty: Optional[float] = None
        learning_support: Optional[float] = None
        assistant_response = ""
        raw_helper_response = ""
        test_result: Optional[Dict[str, Any]] = None

        try:
            if action == "edit_code":
                ui.set_code(decision["code"])
                action_counts["edit_code"] += 1
                result_summary = "code_updated"

            elif action == "ask_helper":
                assistant_response = ui.ask_helper()
                raw_helper_response = ui.raw_helper_response()
                helper_requests += 1
                action_counts["ask_helper"] += 1

                helper_state = ui.read_state()
                selected_option = canonical_option(helper_state.get("selected_option"))
                selection_uncertainty = helper_state.get("selection_uncertainty")
                learning_support = helper_state.get("learning_support")

                if selected_option:
                    option_counts[selected_option] += 1
                    result_summary = f"helper_returned_{selected_option}"
                else:
                    result_summary = "helper_returned_unknown_option"

            elif action == "run_tests":
                test_result = ui.run_tests()
                test_runs += 1
                action_counts["run_tests"] += 1
                result_summary = "tests_ran"

                if is_passed_from_result(test_result):
                    passed = True

            elif action == "next_problem":
                test_result = ui.run_tests()
                test_runs += 1
                action_counts["run_tests"] += 1
                action_counts["next_problem_blocked"] += 1
                result_summary = "next_problem_blocked_until_pass"

                if is_passed_from_result(test_result):
                    passed = True

            elif action == "finish":
                test_result = ui.run_tests()
                test_runs += 1
                action_counts["run_tests"] += 1
                action_counts["finish_blocked"] += 1
                result_summary = "finish_blocked_until_pass"

                if is_passed_from_result(test_result):
                    passed = True

            else:
                result_summary = f"unknown_action_{action}"

        except Exception as exc:
            action_counts["errors"] += 1
            last_error = str(exc)
            result_summary = "error"
            raise

        history.append(
            {
                "step": step,
                "action": action,
                "reason": decision.get("reason", ""),
                "decision_attempt": decision.get("decision_attempt"),
                "raw_response": decision.get("raw_response", ""),
                "code": decision.get("code", "") if action == "edit_code" else "",
                "assistant_response": assistant_response,
                "assistant_response_length": len(assistant_response),
                "raw_helper_response": raw_helper_response,
                "raw_helper_response_length": len(raw_helper_response),
                "test_result": test_result,
                "state_before_action": state,
                "result": result_summary,
                "selected_option": selected_option if action == "ask_helper" else "",
                "selection_uncertainty": (
                    selection_uncertainty if action == "ask_helper" else None
                ),
                "learning_support": learning_support if action == "ask_helper" else None,
            }
        )

        if passed:
            break

    final_state = ui.read_state()
    problem_title = final_state.get("problem_title") or problem_title
    passed = passed or ui.tests_passed()
    finished_at = now_iso()

    return {
        "event": "problem",
        "participant_id": participant_id,
        "method": method,
        "problem_index": problem_index,
        "total_problems": total_problems,
        "problem_id": problem_id,
        "problem_title": problem_title,
        "started_at": started_at,
        "finished_at": finished_at,
        "passed": passed,
        "steps_used": len(history),
        "helper_requests": helper_requests,
        "test_runs": test_runs,
        "action_counts": action_counts,
        "option_counts": option_counts,
        "action_history": history,
        "last_error": last_error,
        "stopped_reason": stopped_reason,
        "final_state": summarize_final_state(final_state),
    }


def run_single_experiment(
    args: argparse.Namespace,
    agent: LLMHumanAgent,
    run_number: int,
    total_runs: int,
    block_order: str,
) -> Dict[str, Any]:
    expected_problem_count = args.expected_problems
    problems_per_set = expected_problem_count // 2
    start_stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    base_participant = safe_filename_part(args.participant)
    participant_id = f"{base_participant}_run_{run_number:03d}"
    run_id = f"{participant_id}_{start_stamp}"

    out_dir = PROJECT_ROOT / "selenium_runs"
    out_dir.mkdir(parents=True, exist_ok=True)
    active_folder_name = f"{participant_id}_{start_stamp}_running"
    active_run_dir = out_dir / active_folder_name
    active_run_dir.mkdir(parents=True, exist_ok=False)
    jsonl_path = active_run_dir / "result.jsonl"
    agent.set_raw_log_dir(active_run_dir / "llm_raw_runs")

    study_url = with_llm_study_mode(args.url, active_folder_name, block_order)
    ui: Optional[StudyBrowser] = None
    summaries: List[Dict[str, Any]] = []
    final_run_dir: Optional[Path] = None
    browser_restarts = 0
    problem_retries_used = 0
    run_started_monotonic = time.monotonic()

    set_1_method = (
        "normal_selector" if block_order == "AB" else "empowered_selector"
    )
    set_2_method = (
        "empowered_selector" if block_order == "AB" else "normal_selector"
    )

    try:
        print(
            f"\nRun {run_number}/{total_runs}: {block_order} "
            f"(1-{problems_per_set}={set_1_method}, "
            f"{problems_per_set + 1}-{expected_problem_count}={set_2_method})"
        )
        ui = StudyBrowser(study_url, browser=args.browser, headless=args.headless)
        ui.open()
        ui.configure(participant_id)
        ui.set_condition(set_1_method)
        initial_state = ui.read_state()

        if initial_state.get("method") != set_1_method:
            raise RuntimeError(
                "Frontend condition assignment mismatch: "
                f"expected {set_1_method}, got {initial_state.get('method')}"
            )

        available = ui.get_problem_ids()
        problem_ids = choose_problem_ids(args.problems, available)
        if len(problem_ids) != expected_problem_count:
            raise ValueError(
                "The protocol requires exactly "
                f"{expected_problem_count} problems; found {len(problem_ids)}."
            )

        per_problem_duration_seconds = (
            (args.duration_minutes * 60) / len(problem_ids)
            if args.duration_minutes > 0
            else None
        )
        if per_problem_duration_seconds is not None:
            print(
                f"Per-problem time limit: {per_problem_duration_seconds:.2f} seconds "
                f"({args.duration_minutes:g} minutes / {len(problem_ids)} problems)"
            )

        run_header = {
            "event": "run_started",
            "experiment_revision": EXPECTED_SERVER_REVISION,
            "run_id": run_id,
            "base_participant_id": args.participant,
            "participant_id": participant_id,
            "run_number": run_number,
            "total_runs": total_runs,
            "block_order": block_order,
            "assignment_method": "randomized_counterbalancing",
            "set_1_method": set_1_method,
            "set_2_method": set_2_method,
            "started_at": now_iso(),
            "selected_problem_ids": problem_ids,
            "problem_count": expected_problem_count,
            "assistant_model": initial_state.get("assistant_model"),
            "simulated_programmer_model": agent.config.model,
            "simulated_programmer_max_tokens": agent.config.max_tokens,
            "simulated_programmer_raw_logs": "llm_raw_runs",
            "decision_attempts": args.decision_attempts,
            "problem_retries": args.problem_retries,
            "duration_minutes": args.duration_minutes,
            "duration_limit_scope": "per_problem_equal_share",
            "per_problem_duration_seconds": per_problem_duration_seconds,
            "study_mode": "llm",
        }
        write_jsonl(jsonl_path, run_header)

        for problem_index, problem_id in enumerate(problem_ids, start=1):
            problem_deadline = (
                time.monotonic() + per_problem_duration_seconds
                if per_problem_duration_seconds is not None
                else None
            )

            expected_method = (
                set_1_method
                if problem_index <= problems_per_set
                else set_2_method
            )
            problem_attempt = 0

            while True:
                try:
                    ui.set_condition(expected_method)
                    summary = run_problem(
                        ui=ui,
                        agent=agent,
                        participant_id=participant_id,
                        problem_id=problem_id,
                        problem_index=problem_index,
                        total_problems=expected_problem_count,
                        reset=True,
                        deadline=problem_deadline,
                    )

                    if summary.get("method") != expected_method:
                        raise RuntimeError(
                            f"Problem {problem_index} used "
                            f"{summary.get('method')}; expected "
                            f"{expected_method}. Condition assignment mismatch."
                        )
                    break
                except Exception as exc:
                    if (
                        problem_deadline is not None
                        and time.monotonic() >= problem_deadline
                    ):
                        if is_browser_disconnect(exc):
                            browser_restarts += 1
                            try:
                                ui.close()
                            except Exception:
                                pass
                            ui = StudyBrowser(
                                study_url,
                                browser=args.browser,
                                headless=args.headless,
                            )
                            ui.open()
                            ui.configure(participant_id)
                            ui.set_condition(expected_method)
                        # Re-entering run_problem with an expired deadline creates
                        # the standard failed problem record and allows the run to
                        # advance instead of converting the whole run into a failure.
                        summary = run_problem(
                            ui=ui,
                            agent=agent,
                            participant_id=participant_id,
                            problem_id=problem_id,
                            problem_index=problem_index,
                            total_problems=expected_problem_count,
                            reset=False,
                            deadline=problem_deadline,
                        )
                        break
                    if (
                        not is_recoverable_problem_error(exc)
                        or problem_attempt >= args.problem_retries
                    ):
                        raise

                    problem_attempt += 1
                    problem_retries_used += 1
                    print(
                        f"Recoverable error on problem {problem_index} "
                        f"({problem_id}); retry "
                        f"{problem_attempt}/{args.problem_retries}: {exc}"
                    )

                    if (
                        is_browser_disconnect(exc)
                        or "select problem" in str(exc).lower()
                    ):
                        browser_restarts += 1
                        try:
                            ui.close()
                        except Exception:
                            pass

                        ui = StudyBrowser(
                            study_url,
                            browser=args.browser,
                            headless=args.headless,
                        )
                        ui.open()
                        ui.configure(participant_id)

            summary.update(
                event="problem",
                run_number=run_number,
                problem_position=problem_index,
            )
            summaries.append(summary)
            write_jsonl(jsonl_path, summary)
            print(
                f"{problem_index}/{expected_problem_count} {problem_id} "
                f"[{summary.get('method')}]: "
                f"passed={summary.get('passed')} "
                f"stopped_reason={summary.get('stopped_reason') or 'completed'}"
            )

        timed_out_problems = sum(
            summary.get("stopped_reason") == "duration_limit_reached"
            for summary in summaries
        )
        if len(summaries) != expected_problem_count:
            raise RuntimeError(
                "Incomplete run cannot be classified as successful: "
                f"expected {expected_problem_count} problem records, found {len(summaries)}."
            )

        overall_option_counts = empty_option_counts()
        for summary in summaries:
            add_option_counts(overall_option_counts, summary.get("option_counts") or {})

        end_stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        success_dir = out_dir / "success"
        success_dir.mkdir(parents=True, exist_ok=True)
        final_run_dir = success_dir / (
            f"{participant_id}_{start_stamp}_to_{end_stamp}"
        )
        run_result = {
            "event": "run_finished",
            "run_id": run_id,
            "participant_id": participant_id,
            "run_number": run_number,
            "total_runs": total_runs,
            "block_order": block_order,
            "set_1_method": set_1_method,
            "set_2_method": set_2_method,
            "finished_at": now_iso(),
            "attempted_problems": len(summaries),
            "passed_problems": sum(1 for item in summaries if item.get("passed")),
            "all_problems_attempted": (
                len(summaries) == expected_problem_count
            ),
            "browser_restarts": browser_restarts,
            "problem_retries_used": problem_retries_used,
            "problem_ids": problem_ids,
            "overall_option_counts": overall_option_counts,
            "condition_results": summarize_conditions(summaries),
            "duration_limit_reached": timed_out_problems > 0,
            "timed_out_problems": timed_out_problems,
            "per_problem_duration_seconds": per_problem_duration_seconds,
            "elapsed_seconds": round(time.monotonic() - run_started_monotonic, 2),
            "run_folder": str(final_run_dir),
        }
        write_jsonl(jsonl_path, run_result)
        return run_result
    except Exception as exc:
        end_stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        failed_dir = out_dir / "failed"
        failed_dir.mkdir(parents=True, exist_ok=True)
        final_run_dir = failed_dir / (
            f"{participant_id}_{start_stamp}_to_{end_stamp}_failed"
        )
        failure_traceback = traceback.format_exc()
        failure_result = {
            "event": "run_failed",
            "run_id": run_id,
            "participant_id": participant_id,
            "run_number": run_number,
            "block_order": block_order,
            "finished_at": now_iso(),
            "error": str(exc),
            "exception_type": type(exc).__name__,
            "failure_reason": "exception",
            "duration_limit_reached": False,
            "traceback": failure_traceback,
            "completed_problems": len(summaries),
            "browser_restarts": browser_restarts,
            "problem_retries_used": problem_retries_used,
            "simulated_programmer_raw_logs": "llm_raw_runs",
            "run_folder": str(final_run_dir),
        }
        write_jsonl(jsonl_path, failure_result)
        # Preserve the failed run and allow the remaining planned runs to
        # continue. KeyboardInterrupt/SystemExit are not caught by this block.
        return failure_result
    finally:
        if ui is not None:
            try:
                ui.close()
            except Exception:
                pass
        if final_run_dir is None:
            end_stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            final_run_dir = out_dir / (
                f"{participant_id}_{start_stamp}_to_{end_stamp}"
            )
        if active_run_dir.exists():
            active_run_dir.rename(final_run_dir)
            print(f"Run folder: {final_run_dir}")


def main() -> None:
    args = parse_args()
    if args.runs < 1:
        raise ValueError("--runs must be at least 1")
    if args.expected_problems < 2 or args.expected_problems % 2:
        raise ValueError("--expected-problems must be a positive even number")
    if args.decision_attempts < 1:
        raise ValueError("--decision-attempts must be at least 1")
    if args.problem_retries < 0:
        raise ValueError("--problem-retries cannot be negative")
    if args.duration_minutes < 0:
        raise ValueError("--duration-minutes cannot be negative")

    verify_server_revision(args.url)

    agent = LLMHumanAgent.from_env(
        args.env,
        decision_attempts=args.decision_attempts,
    )
    assignments = generate_run_assignments(args.runs)
    print(f"Planned block assignments: {assignments}")

    results: List[Dict[str, Any]] = []
    for run_number, block_order in enumerate(assignments, start=1):
        results.append(
            run_single_experiment(
                args=args,
                agent=agent,
                run_number=run_number,
                total_runs=args.runs,
                block_order=block_order,
            )
        )

    completed_count = sum(result.get("event") == "run_finished" for result in results)
    failed_count = sum(result.get("event") == "run_failed" for result in results)
    print(
        f"\nCompleted {completed_count}/{args.runs} runs successfully; "
        f"{failed_count} run(s) failed."
    )


if __name__ == "__main__":
    main()
