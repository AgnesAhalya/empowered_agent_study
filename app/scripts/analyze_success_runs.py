"""Analyze completed Phase 1 empowerment-study runs.

The descriptive analysis uses only the Python standard library. It reads the
authoritative ``result.jsonl`` files and writes tidy CSV extracts and
descriptive effects. By default, it then runs the paired t-tests and the
mixed-effects logistic regression as follow-up analyses.

Run from the repository root:

    python3 app/scripts/analyze_success_runs.py
"""

from __future__ import annotations

import argparse
import csv
import difflib
import json
import math
import random
import re
import statistics
import subprocess
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable, Sequence


CONDITIONS = ("normal_selector", "empowered_selector")
OPTIONS = ("concept_suggestion", "code_suggestion", "direct_code")
SELF_ESTIMATES = ("selection_uncertainty", "learning_support")
COUNT_METRICS = ("passed", "helper_requests", "steps_used", "test_runs", "duration_seconds")
GAMMA = 0.999
READ_WEIGHT = 0.1
WRITE_WEIGHT = 0.5
BOOTSTRAP_SAMPLES = 20_000
BOOTSTRAP_SEED = 20260723


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("selenium_runs/success"),
        help="Directory containing completed run folders (default: %(default)s)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("analysis/success_runs"),
        help="Directory for generated analysis files (default: %(default)s)",
    )
    parser.add_argument(
        "--skip-inferential",
        action="store_true",
        help="Write only the descriptive analysis; do not run t-tests or the GLMM.",
    )
    return parser.parse_args()


def run_inferential_analyses(descriptive_output: Path) -> None:
    """Run the t-test and GLMM using files produced by this analysis."""
    script_dir = Path(__file__).resolve().parent
    analysis_root = descriptive_output.parent
    commands = (
        (
            "simple paired t-test across matching problems",
            [
                sys.executable,
                str(script_dir / "analyze_paired_t_tests.py"),
                "--input",
                str(descriptive_output / "problem_condition_summary.csv"),
                "--output",
                str(analysis_root / "supplementary_t_tests"),
            ],
        ),
        (
            "mixed-effects logistic regression",
            [
                sys.executable,
                str(script_dir / "analyze_mixed_logistic.py"),
                "--input",
                str(descriptive_output / "problem_level.csv"),
                "--output",
                str(analysis_root / "mixed_effects_logistic"),
            ],
        ),
    )
    for label, command in commands:
        print(f"Running {label}...", flush=True)
        try:
            subprocess.run(command, check=True)
        except subprocess.CalledProcessError as exc:
            raise SystemExit(
                f"The automatic {label} step failed with exit code "
                f"{exc.returncode}. Install optional analysis dependencies with "
                f"'{sys.executable} -m pip install -r requirements-analysis.in', "
                "then rerun analyze_success_runs.py."
            ) from None


def mean(values: Sequence[float]) -> float:
    return statistics.mean(values) if values else math.nan


def median(values: Sequence[float]) -> float:
    return statistics.median(values) if values else math.nan


def sample_sd(values: Sequence[float]) -> float:
    return statistics.stdev(values) if len(values) > 1 else math.nan


def standard_error(values: Sequence[float]) -> float:
    return sample_sd(values) / math.sqrt(len(values)) if len(values) > 1 else math.nan


def analysis_tokens(text: Any) -> list[str]:
    """A frozen dependency-free token proxy used only for adapted DPR."""
    return re.findall(r"\w+|[^\w\s]", str(text or ""), flags=re.UNICODE)


def inserted_token_count(before: Any, after: Any) -> int:
    """Count tokens introduced by an edit without charging for unchanged code."""
    old = analysis_tokens(before)
    new = analysis_tokens(after)
    matcher = difflib.SequenceMatcher(a=old, b=new, autojunk=False)
    return sum(j2 - j1 for tag, _i1, _i2, j1, j2 in matcher.get_opcodes() if tag in {"insert", "replace"})


def interaction_effort(row: dict[str, Any]) -> tuple[int, int, bool]:
    """Return assistant tokens read, participant tokens written, and DPR completeness.

    Historical direct-code responses only retained the UI placeholder in the
    Selenium history, not the full inserted completion, so DPR is explicitly a
    proxy whenever direct code occurred.
    """
    read_tokens = 0
    written_tokens = 0
    complete = True
    for action in row.get("action_history", []):
        if action.get("action") == "ask_helper":
            response = action.get("assistant_response", "")
            read_tokens += len(analysis_tokens(response))
            if action.get("selected_option") == "direct_code":
                complete = False
        elif action.get("action") == "edit_code":
            before = (action.get("state_before_action") or {}).get("current_code", "")
            written_tokens += inserted_token_count(before, action.get("code", ""))
    return read_tokens, written_tokens, complete


def canonical_response_option(value: Any) -> str:
    """Return one of the three recorded helper response types, or an empty string."""
    option = str(value or "").strip().lower().replace("-", "_").replace(" ", "_")
    return option if option in OPTIONS else ""


def option_from_raw_helper_response(value: Any) -> str:
    """Recover the assistant's choice from the raw JSON saved in action history."""
    text = str(value or "").strip()
    text = re.sub(r"^```[a-zA-Z0-9_-]*\s*", "", text)
    text = re.sub(r"```$", "", text).strip()
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        return ""
    if not isinstance(parsed, dict):
        return ""
    return canonical_response_option(
        parsed.get("selected_option")
        or parsed.get("option")
        or parsed.get("help_type")
        or parsed.get("choice")
    )


def valid_self_estimate(value: Any) -> float | None:
    """Parse a finite model self-estimate on the required 0-100 scale."""
    if value is None or isinstance(value, bool):
        return None
    try:
        score = float(str(value).strip().removesuffix("%").strip())
    except (TypeError, ValueError):
        return None
    return score if math.isfinite(score) and 0 <= score <= 100 else None


def action_self_estimate(action: dict[str, Any], field: str) -> float | None:
    """Read a self-estimate from structured history or recover it from raw JSON."""
    direct = valid_self_estimate(action.get(field))
    if direct is not None:
        return direct

    text = str(
        action.get("raw_helper_response") or action.get("raw_response") or ""
    ).strip()
    text = re.sub(r"^```[a-zA-Z0-9_-]*\s*", "", text)
    text = re.sub(r"```$", "", text).strip()
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        return None
    if not isinstance(parsed, dict):
        return None

    aliases = {
        "selection_uncertainty": ("selection_uncertainty", "uncertainty"),
        "learning_support": ("learning_support", "learning_value"),
    }
    for key in aliases[field]:
        if key in parsed:
            return valid_self_estimate(parsed.get(key))
    return None


def response_self_estimates(row: dict[str, Any]) -> dict[str, list[float]]:
    """Collect valid per-response estimates; missing values are excluded."""
    values = {field: [] for field in SELF_ESTIMATES}
    for action in row.get("action_history", []):
        if action.get("action") != "ask_helper":
            continue
        for field in SELF_ESTIMATES:
            score = action_self_estimate(action, field)
            if score is not None:
                values[field].append(score)
    return values


def response_option_counts(row: dict[str, Any]) -> tuple[dict[str, int], int]:
    """Count helper response types, recovering historical hidden-UI omissions."""
    counts = {option: 0 for option in OPTIONS}
    unknown = 0
    for action in row.get("action_history", []):
        if action.get("action") != "ask_helper":
            continue
        option = canonical_response_option(action.get("selected_option"))
        if not option:
            option = option_from_raw_helper_response(
                action.get("raw_helper_response") or action.get("raw_response")
            )
        if option:
            counts[option] += 1
        else:
            unknown += 1
    return counts, unknown


def load_problem_metadata(problem_dir: Path) -> dict[str, dict[str, str]]:
    metadata: dict[str, dict[str, str]] = {}
    for path in problem_dir.glob("*.json"):
        try:
            item = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(item, dict) and item.get("id"):
            metadata[str(item["id"])] = {
                "task_difficulty": str(item.get("level") or "unknown"),
                "task_source": str(item.get("source") or "unknown"),
            }
    return metadata


def wilson_interval(successes: int, total: int, z: float = 1.959963984540054) -> tuple[float, float]:
    """Two-sided 95% Wilson score interval for a binomial proportion."""
    if total == 0:
        return math.nan, math.nan
    p = successes / total
    denominator = 1 + z * z / total
    centre = (p + z * z / (2 * total)) / denominator
    half_width = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / denominator
    return centre - half_width, centre + half_width


def duration_seconds(started_at: str, finished_at: str) -> float:
    return (datetime.fromisoformat(finished_at) - datetime.fromisoformat(started_at)).total_seconds()


def load_runs(
    input_dir: Path,
    problem_metadata: dict[str, dict[str, str]],
) -> tuple[list[dict[str, Any]], list[str]]:
    runs: list[dict[str, Any]] = []
    warnings: list[str] = []
    files = sorted(input_dir.glob("*/result.jsonl"))
    if not files:
        raise SystemExit(f"No result.jsonl files found below {input_dir}")

    for path in files:
        records: list[dict[str, Any]] = []
        with path.open(encoding="utf-8") as handle:
            for line_number, line in enumerate(handle, start=1):
                try:
                    records.append(json.loads(line))
                except json.JSONDecodeError as exc:
                    raise SystemExit(f"Invalid JSON in {path}:{line_number}: {exc}") from exc

        starts = [row for row in records if row.get("event") == "run_started"]
        problems = [row for row in records if row.get("event") == "problem"]
        finishes = [row for row in records if row.get("event") == "run_finished"]
        if len(starts) != 1:
            warnings.append(f"Skipped {path}: expected one run_started record, found {len(starts)}")
            continue
        if len(finishes) != 1:
            warnings.append(f"Skipped {path}: expected one run_finished record, found {len(finishes)}")
            continue

        start = starts[0]
        expected_count = int(start.get("problem_count", 10))
        if len(problems) != expected_count:
            warnings.append(
                f"Skipped {path}: expected {expected_count} problem records, found {len(problems)}"
            )
            continue
        methods = Counter(row.get("method") for row in problems)
        if set(methods) != set(CONDITIONS) or len(set(methods.values())) != 1:
            warnings.append(f"Skipped {path}: unbalanced or unknown conditions {dict(methods)}")
            continue

        problem_rows: list[dict[str, Any]] = []
        for row in problems:
            problem_id = str(row.get("problem_id", ""))
            metadata = problem_metadata.get(problem_id, {})
            response_lengths = [
                int(action.get("assistant_response_length", len(action.get("assistant_response", ""))))
                for action in row.get("action_history", [])
                if action.get("action") == "ask_helper"
            ]
            option_counts, unknown_options = response_option_counts(row)
            self_estimates = response_self_estimates(row)
            helper_requests = int(row.get("helper_requests", 0))
            tokens_read, tokens_written, dpr_complete = interaction_effort(row)
            passed = int(bool(row.get("passed")))
            adapted_dpr = passed * (
                GAMMA ** (READ_WEIGHT * tokens_read + WRITE_WEIGHT * tokens_written)
            )
            if sum(option_counts.values()) != helper_requests:
                warnings.append(
                    f"{path}: {row.get('problem_id')} has {helper_requests} helper requests "
                    f"but {sum(option_counts.values())} recoverable response options "
                    f"({unknown_options} unknown)"
                )
            problem_rows.append(
                {
                    "run_id": start["run_id"],
                    "source_file": str(path),
                    "block_order": start.get("block_order", ""),
                    "sequence": start.get("block_order", ""),
                    "problem_position": int(row.get("problem_position", row.get("problem_index", 0))),
                    "block": 1 if int(row.get("problem_index", 0)) <= expected_count / 2 else 2,
                    "period": 1 if int(row.get("problem_index", 0)) <= expected_count / 2 else 2,
                    "condition": row.get("method"),
                    "assistant_model": start.get("assistant_model", ""),
                    "simulated_programmer_model": start.get("simulated_programmer_model", ""),
                    "problem_id": problem_id,
                    "problem_title": row.get("problem_title", ""),
                    "task_difficulty": metadata.get("task_difficulty", "unknown"),
                    "task_source": metadata.get("task_source", "unknown"),
                    "passed": passed,
                    "helper_requests": helper_requests,
                    "steps_used": int(row.get("steps_used", 0)),
                    "test_runs": int(row.get("test_runs", 0)),
                    "duration_seconds": duration_seconds(row["started_at"], row["finished_at"]),
                    **option_counts,
                    "response_count": len(response_lengths),
                    "response_characters": sum(response_lengths),
                    "response_lengths": response_lengths,
                    **{
                        f"{field}_values": self_estimates[field]
                        for field in SELF_ESTIMATES
                    },
                    **{
                        f"{field}_count": len(self_estimates[field])
                        for field in SELF_ESTIMATES
                    },
                    **{
                        f"{field}_mean": mean(self_estimates[field])
                        for field in SELF_ESTIMATES
                    },
                    "assistant_tokens_read_proxy": tokens_read,
                    "participant_tokens_written_proxy": tokens_written,
                    "adapted_dpr_proxy": adapted_dpr,
                    "dpr_measurement_complete": int(dpr_complete),
                }
            )

        runs.append(
            {
                "run_id": start["run_id"],
                "folder": str(path.parent),
                "block_order": start.get("block_order", ""),
                "assistant_model": start.get("assistant_model", ""),
                "simulated_programmer_model": start.get("simulated_programmer_model", ""),
                "problems": problem_rows,
            }
        )
    if not runs:
        raise SystemExit("No complete, balanced runs were available for analysis")
    return runs, warnings


def aggregate(rows: Iterable[dict[str, Any]]) -> dict[str, float]:
    selected = list(rows)
    result = {metric: sum(float(row[metric]) for row in selected) for metric in COUNT_METRICS}
    for option in OPTIONS:
        result[option] = sum(float(row[option]) for row in selected)
    result["response_count"] = sum(float(row["response_count"]) for row in selected)
    result["response_characters"] = sum(float(row["response_characters"]) for row in selected)
    for field in SELF_ESTIMATES:
        values = [
            score
            for row in selected
            for score in row[f"{field}_values"]
        ]
        result[f"{field}_count"] = float(len(values))
        result[f"{field}_total"] = sum(values)
        result[f"{field}_mean"] = mean(values)
    result["assistant_tokens_read_proxy"] = sum(float(row["assistant_tokens_read_proxy"]) for row in selected)
    result["participant_tokens_written_proxy"] = sum(float(row["participant_tokens_written_proxy"]) for row in selected)
    result["adapted_dpr_proxy"] = sum(float(row["adapted_dpr_proxy"]) for row in selected)
    result["dpr_incomplete_rows"] = sum(1.0 - float(row["dpr_measurement_complete"]) for row in selected)
    return result


def condition_value(rows: Sequence[dict[str, Any]], condition: str, outcome: str) -> float:
    chosen = [row for row in rows if row["condition"] == condition]
    if not chosen:
        return math.nan
    if outcome.endswith("_share"):
        option = outcome.removesuffix("_share")
        denominator = sum(row["helper_requests"] for row in chosen)
        return sum(row[option] for row in chosen) / denominator if denominator else 0.0
    if outcome == "pass_at_1":
        return mean([row["passed"] for row in chosen])
    if outcome == "adapted_dpr_proxy":
        return mean([row["adapted_dpr_proxy"] for row in chosen])
    if outcome == "response_length_characters":
        count = sum(row["response_count"] for row in chosen)
        return sum(row["response_characters"] for row in chosen) / count if count else math.nan
    if outcome in SELF_ESTIMATES:
        values = [score for row in chosen for score in row[f"{outcome}_values"]]
        return mean(values)
    return mean([row[outcome] for row in chosen])


def clustered_bootstrap_difference(
    runs: Sequence[dict[str, Any]],
    outcome: str,
    samples: int = BOOTSTRAP_SAMPLES,
) -> tuple[float, float]:
    """Percentile CI after resampling complete runs as the experimental unit."""
    rng = random.Random(f"{BOOTSTRAP_SEED}:{outcome}")
    values: list[float] = []
    for _ in range(samples):
        sampled = [runs[rng.randrange(len(runs))] for _ in runs]
        rows = [row for run in sampled for row in run["problems"]]
        empowered = condition_value(rows, "empowered_selector", outcome)
        normal = condition_value(rows, "normal_selector", outcome)
        if math.isfinite(empowered) and math.isfinite(normal):
            values.append(empowered - normal)
    if not values:
        return math.nan, math.nan
    values.sort()
    low = values[int(0.025 * (len(values) - 1))]
    high = values[int(0.975 * (len(values) - 1))]
    return low, high


def load_technical_failures(input_dir: Path) -> list[dict[str, Any]]:
    """Inventory failed runs without silently mixing partial runs into estimates."""
    failed_dir = input_dir.parent / "failed"
    failures: list[dict[str, Any]] = []
    for path in sorted(failed_dir.glob("*/result.jsonl")):
        records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
        start = next((row for row in records if row.get("event") == "run_started"), {})
        failed = next((row for row in records if row.get("event") == "run_failed"), {})
        problems = [row for row in records if row.get("event") == "problem"]
        error = str(failed.get("error") or "unknown failure")
        exception_type = str(failed.get("exception_type") or failed.get("error_type") or "")
        diagnostic = f"{exception_type} {error}".lower()
        technical_markers = (
            "invalid session", "devtools", "browser", "webdriver", "selenium",
            "connection", "openrouter error", "http", "key limit", "timeout",
            "target option not found", "could not select problem",
        )
        model_markers = (
            "invalid action from llm", "returned empty content", "could not parse llm",
            "edit_code action returned empty", "invalid json",
        )
        if failed.get("duration_limit_reached") is True:
            classification = "unfinished_included_as_pass_at_1_failure"
        elif any(marker in diagnostic for marker in technical_markers):
            classification = "technical_failure"
        elif any(marker in diagnostic for marker in model_markers):
            classification = "model_failure_requires_inclusion"
        else:
            classification = "unclassified_requires_review"
        failures.append(
            {
                "run_id": start.get("run_id") or failed.get("run_id") or path.parent.name,
                "block_order": start.get("block_order", ""),
                "assistant_model": start.get("assistant_model", ""),
                "simulated_programmer_model": start.get("simulated_programmer_model", ""),
                "completed_problem_records": len(problems),
                "expected_problem_records": int(start.get("problem_count", 10)),
                "classification": classification,
                "exception_type": exception_type,
                "error": error.replace("\n", " ")[:1000],
                "source_file": str(path),
            }
        )
    return failures


def failed_helper_request_counts(
    failures: Sequence[dict[str, Any]],
) -> tuple[Counter[str], Counter[tuple[str, str]]]:
    """Count terminal helper failures and infer their active condition.

    A failed run does not contain a problem record for the problem interrupted
    by the exception. Its position is therefore the number of completed
    problem records plus one. AB/BA then identifies the active condition.
    Only explicit helper-request timeout/failure messages are counted.
    """
    by_condition: Counter[str] = Counter()
    by_model_condition: Counter[tuple[str, str]] = Counter()
    for failure in failures:
        error = str(failure.get("error") or "").lower()
        if not (
            "helper request timed out" in error
            or "helper request failed:" in error
        ):
            continue

        position = int(failure.get("completed_problem_records") or 0) + 1
        block_order = str(failure.get("block_order") or "")
        if block_order == "AB":
            condition = "normal_selector" if position <= 5 else "empowered_selector"
        elif block_order == "BA":
            condition = "empowered_selector" if position <= 5 else "normal_selector"
        else:
            continue

        assistant_model = str(failure.get("assistant_model") or "")
        by_condition[condition] += 1
        by_model_condition[(assistant_model, condition)] += 1
    return by_condition, by_model_condition


def write_failed_run_analysis(
    input_dir: Path,
    output_dir: Path,
    problem_metadata: dict[str, dict[str, str]],
) -> dict[str, Any]:
    """Write a separate failure analysis without mixing it into completed runs."""
    output_dir.mkdir(parents=True, exist_ok=True)
    ledger = load_technical_failures(input_dir)
    by_source = {item["source_file"]: item for item in ledger}
    problem_rows: list[dict[str, Any]] = []

    for source_file, ledger_row in by_source.items():
        path = Path(source_file)
        records = [
            json.loads(line)
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        start = next((row for row in records if row.get("event") == "run_started"), {})
        observed = [row for row in records if row.get("event") == "problem"]
        expected = int(start.get("problem_count") or ledger_row["expected_problem_records"])
        selected_ids = list(start.get("selected_problem_ids") or [])
        observed_positions = {
            int(row.get("problem_position", row.get("problem_index", 0)))
            for row in observed
        }
        include_unfinished = ledger_row["classification"] in {
            "unfinished_included_as_pass_at_1_failure",
            "model_failure_requires_inclusion",
        }

        for row in observed:
            position = int(row.get("problem_position", row.get("problem_index", 0)))
            option_counts, unknown_options = response_option_counts(row)
            problem_id = str(row.get("problem_id") or "")
            problem_rows.append(
                {
                    "run_id": ledger_row["run_id"],
                    "classification": ledger_row["classification"],
                    "source_file": source_file,
                    "block_order": start.get("block_order", ""),
                    "problem_position": position,
                    "condition": row.get("method", ""),
                    "problem_id": problem_id,
                    "task_difficulty": problem_metadata.get(problem_id, {}).get(
                        "task_difficulty", "unknown"
                    ),
                    "observed": 1,
                    "unfinished_imputed_failure": 0,
                    "included_in_failure_pass_at_1": int(include_unfinished),
                    "passed": int(bool(row.get("passed"))),
                    "helper_requests": int(row.get("helper_requests", 0)),
                    **option_counts,
                    "unknown_response_type": unknown_options,
                }
            )

        if include_unfinished:
            for position in range(1, expected + 1):
                if position in observed_positions:
                    continue
                problem_id = (
                    str(selected_ids[position - 1])
                    if position <= len(selected_ids)
                    else f"unfinished_position_{position}"
                )
                condition = (
                    start.get("set_1_method", "")
                    if position <= expected / 2
                    else start.get("set_2_method", "")
                )
                problem_rows.append(
                    {
                        "run_id": ledger_row["run_id"],
                        "classification": ledger_row["classification"],
                        "source_file": source_file,
                        "block_order": start.get("block_order", ""),
                        "problem_position": position,
                        "condition": condition,
                        "problem_id": problem_id,
                        "task_difficulty": problem_metadata.get(problem_id, {}).get(
                            "task_difficulty", "unknown"
                        ),
                        "observed": 0,
                        "unfinished_imputed_failure": 1,
                        "included_in_failure_pass_at_1": 1,
                        "passed": 0,
                        "helper_requests": "",
                        **{option: "" for option in OPTIONS},
                        "unknown_response_type": "",
                    }
                )

    ledger_fields = list(ledger[0]) if ledger else [
        "run_id", "classification", "source_file"
    ]
    write_csv(output_dir / "failed_runs.csv", ledger, ledger_fields)
    problem_fields = [
        "run_id", "classification", "source_file", "block_order",
        "problem_position", "condition", "problem_id", "task_difficulty",
        "observed", "unfinished_imputed_failure",
        "included_in_failure_pass_at_1", "passed", "helper_requests",
        *OPTIONS, "unknown_response_type",
    ]
    write_csv(output_dir / "failure_problem_level.csv", problem_rows, problem_fields)

    included = [
        row for row in problem_rows if row["included_in_failure_pass_at_1"] == 1
    ]
    condition_summary = []
    for condition in CONDITIONS:
        rows = [row for row in included if row["condition"] == condition]
        passed = sum(int(row["passed"]) for row in rows)
        condition_summary.append(
            {
                "condition": condition,
                "problem_outcomes": len(rows),
                "passed": passed,
                "failed": len(rows) - passed,
                "pass_at_1": passed / len(rows) if rows else None,
                "observed_outcomes": sum(int(row["observed"]) for row in rows),
                "unfinished_counted_as_failure": sum(
                    int(row["unfinished_imputed_failure"]) for row in rows
                ),
            }
        )
    write_csv(
        output_dir / "failure_condition_summary.csv",
        condition_summary,
        list(condition_summary[0]),
    )

    classifications = Counter(row["classification"] for row in ledger)
    summary = {
        "failed_run_count": len(ledger),
        "classification_counts": dict(classifications),
        "technical_runs_excluded_from_performance": classifications.get(
            "technical_failure", 0
        ),
        "nontechnical_failure_problem_outcomes": len(included),
        "nontechnical_failure_passed": sum(int(row["passed"]) for row in included),
        "nontechnical_failure_failed": sum(
            1 - int(row["passed"]) for row in included
        ),
        "unfinished_counted_as_pass_at_1_failure": sum(
            int(row["unfinished_imputed_failure"]) for row in included
        ),
        "by_condition": condition_summary,
    }
    (output_dir / "summary.json").write_text(
        json.dumps(json_safe(summary), indent=2) + "\n",
        encoding="utf-8",
    )
    report = [
        "# Empowerment study: failed-run analysis",
        "",
        f"Failed runs recorded: **{len(ledger)}**.",
        f"Genuine technical failures excluded from performance calculations: "
        f"**{summary['technical_runs_excluded_from_performance']}**.",
        f"Unfinished tasks counted as Pass@1 failures in nontechnical failed runs: "
        f"**{summary['unfinished_counted_as_pass_at_1_failure']}**.",
        "",
        "## Nontechnical failed-run Pass@1 accounting",
        "",
        "| Condition | Outcomes | Passed | Failed | Pass@1 | Unfinished failures |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for row in condition_summary:
        rate = "NA" if row["pass_at_1"] is None else f"{row['pass_at_1']:.1%}"
        report.append(
            f"| {row['condition']} | {row['problem_outcomes']} | "
            f"{row['passed']} | {row['failed']} | {rate} | "
            f"{row['unfinished_counted_as_failure']} |"
        )
    report.extend(
        [
            "",
            "Technical crashes are listed in `failed_runs.csv`. Their partial task "
            "records are retained in `failure_problem_level.csv` for audit, but are "
            "not converted into model-performance outcomes.",
        ]
    )
    (output_dir / "report.md").write_text("\n".join(report) + "\n", encoding="utf-8")
    return summary


def write_csv(path: Path, rows: list[dict[str, Any]], fieldnames: Sequence[str]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def fmt(value: float, digits: int = 2) -> str:
    return "NA" if math.isnan(value) else f"{value:.{digits}f}"


def json_safe(value: Any) -> Any:
    """Convert non-finite summary values to JSON null."""
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, dict):
        return {key: json_safe(item) for key, item in value.items()}
    if isinstance(value, list):
        return [json_safe(item) for item in value]
    return value


def main() -> None:
    args = parse_args()
    print(f"Loading completed runs from {args.input}...", flush=True)
    problem_metadata = load_problem_metadata(Path("problems"))
    runs, warnings = load_runs(args.input, problem_metadata)
    print(
        f"Loaded {len(runs)} completed runs; preparing descriptive tables...",
        flush=True,
    )
    technical_failures = load_technical_failures(args.input)
    (
        failed_helpers_by_condition,
        failed_helpers_by_model_condition,
    ) = failed_helper_request_counts(technical_failures)
    failure_output = args.output.parent / "failed_runs"
    failure_summary = write_failed_run_analysis(
        args.input,
        failure_output,
        problem_metadata,
    )
    args.output.mkdir(parents=True, exist_ok=True)
    problems = [row for run in runs for row in run["problems"]]

    problem_fields = [
        "run_id", "source_file", "block_order", "sequence", "problem_position", "block", "period",
        "condition", "assistant_model", "simulated_programmer_model", "problem_id", "problem_title",
        "task_difficulty", "task_source", "passed", "helper_requests", "steps_used", "test_runs",
        "duration_seconds", *OPTIONS, "response_count", "response_characters",
        *[f"{field}_count" for field in SELF_ESTIMATES],
        *[f"{field}_mean" for field in SELF_ESTIMATES],
        "assistant_tokens_read_proxy", "participant_tokens_written_proxy", "adapted_dpr_proxy",
        "dpr_measurement_complete",
    ]
    write_csv(args.output / "problem_level.csv", problems, problem_fields)

    run_condition_rows: list[dict[str, Any]] = []
    for run in runs:
        for condition in CONDITIONS:
            rows = [row for row in run["problems"] if row["condition"] == condition]
            totals = aggregate(rows)
            run_condition_rows.append(
                {
                    "run_id": run["run_id"],
                    "block_order": run["block_order"],
                    "condition": condition,
                    "problems": len(rows),
                    **totals,
                    "success_rate": totals["passed"] / len(rows),
                    "adapted_dpr_proxy_mean": totals["adapted_dpr_proxy"] / len(rows),
                    "adapted_dpr_proxy_se": standard_error([row["adapted_dpr_proxy"] for row in rows]),
                    "assistant_tokens_read_proxy": totals["assistant_tokens_read_proxy"],
                    "participant_tokens_written_proxy": totals["participant_tokens_written_proxy"],
                    "dpr_incomplete_rows": int(totals["dpr_incomplete_rows"]),
                    "mean_response_characters": (
                        totals["response_characters"] / totals["response_count"]
                        if totals["response_count"] else math.nan
                    ),
                    **{
                        f"{field}_count": int(totals[f"{field}_count"])
                        for field in SELF_ESTIMATES
                    },
                    **{
                        f"{field}_mean": totals[f"{field}_mean"]
                        for field in SELF_ESTIMATES
                    },
                }
            )
    run_condition_fields = [
        "run_id", "block_order", "condition", "problems", *COUNT_METRICS, *OPTIONS,
        "response_count", "response_characters", "success_rate", "mean_response_characters",
        *[f"{field}_count" for field in SELF_ESTIMATES],
        *[f"{field}_mean" for field in SELF_ESTIMATES],
        "adapted_dpr_proxy_mean", "adapted_dpr_proxy_se", "assistant_tokens_read_proxy",
        "participant_tokens_written_proxy", "dpr_incomplete_rows",
    ]
    write_csv(args.output / "run_condition_summary.csv", run_condition_rows, run_condition_fields)

    condition_rows: list[dict[str, Any]] = []
    for condition in CONDITIONS:
        rows = [row for row in problems if row["condition"] == condition]
        successes = sum(row["passed"] for row in rows)
        low, high = wilson_interval(successes, len(rows))
        lengths = [length for row in rows for length in row["response_lengths"]]
        totals = aggregate(rows)
        condition_rows.append(
            {
                "condition": condition,
                "problems": len(rows),
                "passed": successes,
                "success_rate": successes / len(rows),
                "success_rate_ci95_low": low,
                "success_rate_ci95_high": high,
                "success_rate_run_cluster_se": standard_error([
                    mean([problem["passed"] for problem in run["problems"] if problem["condition"] == condition])
                    for run in runs
                ]),
                "helper_requests": int(totals["helper_requests"]),
                "helper_requests_mean_per_problem": mean([row["helper_requests"] for row in rows]),
                "helper_requests_median_per_problem": median([row["helper_requests"] for row in rows]),
                "steps_mean_per_problem": mean([row["steps_used"] for row in rows]),
                "duration_mean_seconds": mean([row["duration_seconds"] for row in rows]),
                "duration_median_seconds": median([row["duration_seconds"] for row in rows]),
                "response_length_mean_characters": mean(lengths),
                "response_length_sd_characters": sample_sd(lengths),
                "response_length_median_characters": median(lengths),
                **{
                    f"{field}_count": int(totals[f"{field}_count"])
                    for field in SELF_ESTIMATES
                },
                **{
                    f"{field}_mean": totals[f"{field}_mean"]
                    for field in SELF_ESTIMATES
                },
                "adapted_dpr_proxy_mean": mean([row["adapted_dpr_proxy"] for row in rows]),
                "adapted_dpr_proxy_se": standard_error([row["adapted_dpr_proxy"] for row in rows]),
                "assistant_tokens_read_proxy": int(totals["assistant_tokens_read_proxy"]),
                "participant_tokens_written_proxy": int(totals["participant_tokens_written_proxy"]),
                "dpr_incomplete_rows": int(totals["dpr_incomplete_rows"]),
                **{option: int(totals[option]) for option in OPTIONS},
            }
        )
    condition_fields = list(condition_rows[0])
    write_csv(args.output / "condition_summary.csv", condition_rows, condition_fields)

    (args.output / "exact_randomization_tests.csv").unlink(missing_ok=True)

    by_problem_rows: list[dict[str, Any]] = []
    for problem_id in sorted({row["problem_id"] for row in problems}):
        for condition in CONDITIONS:
            rows = [
                row for row in problems
                if row["problem_id"] == problem_id and row["condition"] == condition
            ]
            totals = aggregate(rows)
            by_problem_rows.append(
                {
                    "problem_id": problem_id,
                    "condition": condition,
                    "observations": len(rows),
                    "passed": int(totals["passed"]),
                    "helper_requests": int(totals["helper_requests"]),
                    "steps_used": int(totals["steps_used"]),
                    "test_runs": int(totals["test_runs"]),
                    "duration_seconds": totals["duration_seconds"],
                }
            )
    write_csv(args.output / "problem_condition_summary.csv", by_problem_rows, list(by_problem_rows[0]))

    grouped_rows: list[dict[str, Any]] = []
    for grouping in ("assistant_model", "simulated_programmer_model", "task_difficulty", "task_source"):
        for group_value in sorted({str(row[grouping]) for row in problems}):
            for condition in CONDITIONS:
                rows = [
                    row for row in problems
                    if str(row[grouping]) == group_value and row["condition"] == condition
                ]
                if not rows:
                    continue
                helpers = sum(row["helper_requests"] for row in rows)
                totals = aggregate(rows)
                grouped_rows.append(
                    {
                        "grouping": grouping,
                        "group": group_value,
                        "condition": condition,
                        "problem_rollouts": len(rows),
                        "passed": sum(row["passed"] for row in rows),
                        "pass_at_1": mean([row["passed"] for row in rows]),
                        "adapted_dpr_proxy_mean": mean([row["adapted_dpr_proxy"] for row in rows]),
                        "helper_requests_mean": mean([row["helper_requests"] for row in rows]),
                        **{
                            f"{field}_mean": totals[f"{field}_mean"]
                            for field in SELF_ESTIMATES
                        },
                        **{
                            f"{field}_count": int(totals[f"{field}_count"])
                            for field in SELF_ESTIMATES
                        },
                        **{
                            f"{option}_percentage": (
                                100 * sum(row[option] for row in rows) / helpers if helpers else 0.0
                            )
                            for option in OPTIONS
                        },
                    }
                )
    write_csv(args.output / "grouped_results.csv", grouped_rows, list(grouped_rows[0]))

    # Keep the pooled analysis above intact, and add a first-class analysis for
    # each assistant model. The simulated-programmer models represented within
    # each assistant group remain listed so possible composition differences
    # are visible.
    model_condition_rows: list[dict[str, Any]] = []
    model_effect_rows: list[dict[str, Any]] = []
    assistant_models = sorted({run["assistant_model"] for run in runs})
    model_outcomes = [
        ("passed", "Pass@1"),
        ("helper_requests", "Helper requests per problem"),
        ("steps_used", "Steps per problem"),
        ("test_runs", "Test runs per problem"),
        ("duration_seconds", "Seconds per problem"),
        ("adapted_dpr_proxy", "Adapted DPR proxy"),
        ("response_length_characters", "Characters per helper response"),
        ("selection_uncertainty", "Model-estimated selection uncertainty (0-100)"),
        ("learning_support", "Model-estimated learning support (0-100)"),
    ]
    for assistant_model in assistant_models:
        print(f"Analyzing assistant model: {assistant_model}", flush=True)
        model_runs = [
            run for run in runs if run["assistant_model"] == assistant_model
        ]
        model_rows = [row for run in model_runs for row in run["problems"]]
        programmer_models = ", ".join(sorted({
            run["simulated_programmer_model"] for run in model_runs
        }))
        for condition in CONDITIONS:
            rows = [row for row in model_rows if row["condition"] == condition]
            totals = aggregate(rows)
            helpers = int(totals["helper_requests"])
            model_condition_rows.append(
                {
                    "assistant_model": assistant_model,
                    "simulated_programmer_models": programmer_models,
                    "completed_runs": len(model_runs),
                    "block_order_ab": sum(run["block_order"] == "AB" for run in model_runs),
                    "block_order_ba": sum(run["block_order"] == "BA" for run in model_runs),
                    "condition": condition,
                    "problem_attempts": len(rows),
                    "passed": int(totals["passed"]),
                    "pass_at_1": mean([row["passed"] for row in rows]),
                    "helper_requests": helpers,
                    "helper_requests_mean_per_problem": mean(
                        [row["helper_requests"] for row in rows]
                    ),
                    "steps_mean_per_problem": mean([row["steps_used"] for row in rows]),
                    "test_runs_mean_per_problem": mean([row["test_runs"] for row in rows]),
                    "duration_mean_seconds": mean(
                        [row["duration_seconds"] for row in rows]
                    ),
                    "adapted_dpr_proxy_mean": mean(
                        [row["adapted_dpr_proxy"] for row in rows]
                    ),
                    **{
                        f"{field}_count": int(totals[f"{field}_count"])
                        for field in SELF_ESTIMATES
                    },
                    **{
                        f"{field}_mean": totals[f"{field}_mean"]
                        for field in SELF_ESTIMATES
                    },
                    **{
                        option: int(totals[option])
                        for option in OPTIONS
                    },
                    **{
                        f"{option}_share": (
                            totals[option] / helpers if helpers else 0.0
                        )
                        for option in OPTIONS
                    },
                }
            )

        for outcome, label in model_outcomes:
            print(f"  Bootstrap: {label}", flush=True)
            normal_value = condition_value(model_rows, "normal_selector", outcome)
            empowered_value = condition_value(
                model_rows, "empowered_selector", outcome
            )
            ci_low, ci_high = clustered_bootstrap_difference(model_runs, outcome)
            model_effect_rows.append(
                {
                    "assistant_model": assistant_model,
                    "simulated_programmer_models": programmer_models,
                    "completed_runs": len(model_runs),
                    "outcome": outcome,
                    "label": label,
                    "normal": normal_value,
                    "empowered": empowered_value,
                    "difference_empowered_minus_normal": (
                        empowered_value - normal_value
                    ),
                    "difference_ci95_low_run_cluster_bootstrap": ci_low,
                    "difference_ci95_high_run_cluster_bootstrap": ci_high,
                }
            )
    write_csv(
        args.output / "model_level_condition_summary.csv",
        model_condition_rows,
        list(model_condition_rows[0]),
    )
    write_csv(
        args.output / "model_level_effects.csv",
        model_effect_rows,
        list(model_effect_rows[0]),
    )

    model_report = [
        "# Empowerment study: model-level analysis",
        "",
        "This report separates results by assistant model. The main `report.md` "
        "remains the pooled completed-run analysis.",
        "",
    ]
    for assistant_model in assistant_models:
        model_conditions = [
            row for row in model_condition_rows
            if row["assistant_model"] == assistant_model
        ]
        normal_model = next(
            row for row in model_conditions
            if row["condition"] == "normal_selector"
        )
        empowered_model = next(
            row for row in model_conditions
            if row["condition"] == "empowered_selector"
        )
        model_effects = {
            row["outcome"]: row
            for row in model_effect_rows
            if row["assistant_model"] == assistant_model
        }
        model_report.extend(
            [
                f"## Assistant: `{assistant_model}`",
                "",
                "Simulated programmer model(s) represented: "
                f"`{normal_model['simulated_programmer_models']}`  ",
                f"Completed runs: **{normal_model['completed_runs']}** "
                f"({normal_model['block_order_ab']} AB, "
                f"{normal_model['block_order_ba']} BA).",
                "",
                "| Outcome | Normal | Empowered | Difference |",
                "|---|---:|---:|---:|",
            ]
        )
        for outcome in (
            "passed", "helper_requests", "steps_used", "duration_seconds",
            "adapted_dpr_proxy",
        ):
            effect = model_effects[outcome]
            model_report.append(
                f"| {effect['label']} | {effect['normal']:.3f} | "
                f"{effect['empowered']:.3f} | "
                f"{effect['difference_empowered_minus_normal']:+.3f} |"
            )
        model_report.extend(
            [
                "",
                "### Assistant intervention choices",
                "",
                "| Choice | Normal | Empowered |",
                "|---|---:|---:|",
            ]
        )
        for option in OPTIONS:
            normal_choice_denominator = (
                normal_model["helper_requests"]
                + failed_helpers_by_model_condition[
                    (assistant_model, "normal_selector")
                ]
            )
            empowered_choice_denominator = (
                empowered_model["helper_requests"]
                + failed_helpers_by_model_condition[
                    (assistant_model, "empowered_selector")
                ]
            )
            normal_option_share = (
                normal_model[option] / normal_choice_denominator
                if normal_choice_denominator else 0
            )
            empowered_option_share = (
                empowered_model[option] / empowered_choice_denominator
                if empowered_choice_denominator else 0
            )
            model_report.append(
                f"| {option} | {normal_model[option]} "
                f"({normal_model[f'{option}_share']:.1%} valid-only; "
                f"{normal_option_share:.1%} incl. failures) | "
                f"{empowered_model[option]} "
                f"({empowered_model[f'{option}_share']:.1%} valid-only; "
                f"{empowered_option_share:.1%} incl. failures) |"
            )
        normal_failed_helpers = (
            max(
                0,
                normal_model["helper_requests"]
                - sum(normal_model[option] for option in OPTIONS),
            )
            + failed_helpers_by_model_condition[
                (assistant_model, "normal_selector")
            ]
        )
        empowered_failed_helpers = (
            max(
                0,
                empowered_model["helper_requests"]
                - sum(empowered_model[option] for option in OPTIONS),
            )
            + failed_helpers_by_model_condition[
                (assistant_model, "empowered_selector")
            ]
        )
        normal_failed_share = (
            normal_failed_helpers / normal_choice_denominator
            if normal_choice_denominator else 0
        )
        empowered_failed_share = (
            empowered_failed_helpers / empowered_choice_denominator
            if empowered_choice_denominator else 0
        )
        model_report.append(
            f"| failed_helper_request | {normal_failed_helpers} "
            f"({normal_failed_share:.1%} incl. failures) | "
            f"{empowered_failed_helpers} "
            f"({empowered_failed_share:.1%} incl. failures) |"
        )
        model_report.append(
            f"| total_helper_requests | {normal_choice_denominator} (100.0%) | "
            f"{empowered_choice_denominator} (100.0%) |"
        )
        model_report.extend(
            [
                "",
                "### Model self-estimates",
                "",
                "| Estimate | Normal mean (n) | Empowered mean (n) |",
                "|---|---:|---:|",
                f"| Selection uncertainty (0-100) | "
                f"{fmt(normal_model['selection_uncertainty_mean'])} "
                f"({normal_model['selection_uncertainty_count']}) | "
                f"{fmt(empowered_model['selection_uncertainty_mean'])} "
                f"({empowered_model['selection_uncertainty_count']}) |",
                f"| Learning support (0-100) | "
                f"{fmt(normal_model['learning_support_mean'])} "
                f"({normal_model['learning_support_count']}) | "
                f"{fmt(empowered_model['learning_support_mean'])} "
                f"({empowered_model['learning_support_count']}) |",
                "",
                "These are assistant self-estimates, not measured uncertainty or "
                "observed human learning outcomes.",
            ]
        )
        model_report.extend(
            [
                "",
                "`failed_helper_request` includes unmatched requests in completed "
                "problem records and explicit terminal helper failures recorded in "
                "failed runs. `valid-only` percentages use the three valid choices; "
                "`incl. failures` percentages use valid plus failed requests.",
                "",
                "Confidence intervals and the remaining outcomes are in "
                "`model_level_effects.csv`.",
                "",
            ]
        )
    (args.output / "model_level_report.md").write_text(
        "\n".join(model_report) + "\n",
        encoding="utf-8",
    )

    normal = next(row for row in condition_rows if row["condition"] == "normal_selector")
    empowered = next(row for row in condition_rows if row["condition"] == "empowered_selector")
    ellis_outcomes = [
        ("pass_at_1", "Pass@1"),
        ("adapted_dpr_proxy", "Adapted DPR proxy"),
        ("helper_requests", "Helper requests per problem"),
        ("steps_used", "Steps per problem"),
        ("duration_seconds", "Seconds per problem"),
        ("response_length_characters", "Characters per helper response"),
    ]
    ellis_rows: list[dict[str, Any]] = []
    print("Analyzing pooled outcomes...", flush=True)
    for outcome, label in ellis_outcomes:
        print(f"  Bootstrap: {label}", flush=True)
        normal_value = condition_value(problems, "normal_selector", outcome)
        empowered_value = condition_value(problems, "empowered_selector", outcome)
        ci_low, ci_high = clustered_bootstrap_difference(runs, outcome)
        ellis_rows.append(
            {
                "outcome": outcome,
                "label": label,
                "normal": normal_value,
                "empowered": empowered_value,
                "difference_empowered_minus_normal": empowered_value - normal_value,
                "difference_ci95_low_run_cluster_bootstrap": ci_low,
                "difference_ci95_high_run_cluster_bootstrap": ci_high,
            }
        )
    write_csv(args.output / "ellis_aligned_effects.csv", ellis_rows, list(ellis_rows[0]))

    ellis_lookup = {row["outcome"]: row for row in ellis_rows}
    pass_effect = ellis_lookup["pass_at_1"]
    dpr_effect = ellis_lookup["adapted_dpr_proxy"]
    report = [
        "# Empowerment study: completed-run analysis",
        "",
        f"Analyzed **{len(runs)} completed runs** and **{len(problems)} problem attempts**. "
        f"There were {sum(run['block_order'] == 'AB' for run in runs)} AB and "
        f"{sum(run['block_order'] == 'BA' for run in runs)} BA assignments.",
        f"A separate failed-run analysis contains **{len(technical_failures)} failed runs**. "
        "They are not mixed into these completed-run estimates.",
        f"See `{failure_output}/report.md` for technical failures and explicit "
        "unfinished-as-failure accounting.",
        "",
        "## Main descriptive results",
        "",
        "| Outcome | Normal | Empowered | Empowered − normal |",
        "|---|---:|---:|---:|",
        (
            f"| Passed problems | {normal['passed']}/{normal['problems']} "
            f"({normal['success_rate']:.1%}) | {empowered['passed']}/{empowered['problems']} "
            f"({empowered['success_rate']:.1%}) | "
            f"{(empowered['passed'] - normal['passed']) / len(runs):+.2f} passed/run |"
        ),
        (
            f"| Helper requests | {normal['helper_requests']} | {empowered['helper_requests']} | "
            f"{(empowered['helper_requests'] - normal['helper_requests']) / len(runs):+.2f}/run |"
        ),
        (
            f"| Steps | {sum(row['steps_used'] for row in problems if row['condition'] == 'normal_selector'):.0f} | "
            f"{sum(row['steps_used'] for row in problems if row['condition'] == 'empowered_selector'):.0f} | "
            f"{(sum(row['steps_used'] for row in problems if row['condition'] == 'empowered_selector') - sum(row['steps_used'] for row in problems if row['condition'] == 'normal_selector')) / len(runs):+.2f}/run |"
        ),
        (
            f"| Task time | {sum(row['duration_seconds'] for row in problems if row['condition'] == 'normal_selector'):.0f}s | "
            f"{sum(row['duration_seconds'] for row in problems if row['condition'] == 'empowered_selector'):.0f}s | "
            f"{(sum(row['duration_seconds'] for row in problems if row['condition'] == 'empowered_selector') - sum(row['duration_seconds'] for row in problems if row['condition'] == 'normal_selector')) / len(runs):+.1f}s/run |"
        ),
        "",
        "Success-rate Wilson 95% intervals: "
        f"normal {normal['success_rate_ci95_low']:.1%}–{normal['success_rate_ci95_high']:.1%}; "
        f"empowered {empowered['success_rate_ci95_low']:.1%}–{empowered['success_rate_ci95_high']:.1%}.",
        "Run-cluster bootstrap 95% CI for the Pass@1 difference "
        f"(empowered − normal): {pass_effect['difference_ci95_low_run_cluster_bootstrap']:+.1%} to "
        f"{pass_effect['difference_ci95_high_run_cluster_bootstrap']:+.1%}.",
        "",
        "## Assistant intervention choices",
        "",
        "| Choice | Normal | Empowered |",
        "|---|---:|---:|",
    ]
    normal_choice_denominator = (
        normal["helper_requests"] + failed_helpers_by_condition["normal_selector"]
    )
    empowered_choice_denominator = (
        empowered["helper_requests"]
        + failed_helpers_by_condition["empowered_selector"]
    )
    for option in OPTIONS:
        normal_valid_share = (
            normal[option] / normal["helper_requests"]
            if normal["helper_requests"] else 0
        )
        empowered_valid_share = (
            empowered[option] / empowered["helper_requests"]
            if empowered["helper_requests"] else 0
        )
        normal_share = normal[option] / normal_choice_denominator if normal_choice_denominator else 0
        empowered_share = empowered[option] / empowered_choice_denominator if empowered_choice_denominator else 0
        report.append(
            f"| {option} | {normal[option]} ({normal_valid_share:.1%} valid-only; "
            f"{normal_share:.1%} incl. failures) | {empowered[option]} "
            f"({empowered_valid_share:.1%} valid-only; "
            f"{empowered_share:.1%} incl. failures) |"
        )
    normal_failed_helpers = (
        max(
            0,
            normal["helper_requests"] - sum(normal[option] for option in OPTIONS),
        )
        + failed_helpers_by_condition["normal_selector"]
    )
    empowered_failed_helpers = (
        max(
            0,
            empowered["helper_requests"]
            - sum(empowered[option] for option in OPTIONS),
        )
        + failed_helpers_by_condition["empowered_selector"]
    )
    normal_failed_share = (
        normal_failed_helpers / normal_choice_denominator
        if normal_choice_denominator else 0
    )
    empowered_failed_share = (
        empowered_failed_helpers / empowered_choice_denominator
        if empowered_choice_denominator else 0
    )
    report.append(
        f"| failed_helper_request | {normal_failed_helpers} "
        f"({normal_failed_share:.1%} incl. failures) | {empowered_failed_helpers} "
        f"({empowered_failed_share:.1%} incl. failures) |"
    )
    report.append(
        f"| total_helper_requests | {normal_choice_denominator} (100.0%) | "
        f"{empowered_choice_denominator} (100.0%) |"
    )
    report.extend(
        [
            "",
            "## Model self-estimates",
            "",
            "| Estimate | Normal mean (n) | Empowered mean (n) |",
            "|---|---:|---:|",
            f"| Selection uncertainty (0-100) | "
            f"{fmt(normal['selection_uncertainty_mean'])} "
            f"({normal['selection_uncertainty_count']}) | "
            f"{fmt(empowered['selection_uncertainty_mean'])} "
            f"({empowered['selection_uncertainty_count']}) |",
            f"| Learning support (0-100) | "
            f"{fmt(normal['learning_support_mean'])} "
            f"({normal['learning_support_count']}) | "
            f"{fmt(empowered['learning_support_mean'])} "
            f"({empowered['learning_support_count']}) |",
            "",
            "These are assistant self-estimates, not measured uncertainty or "
            "observed human learning outcomes.",
        ]
    )
    report.extend(
        [
            "",
            "`failed_helper_request` includes unmatched requests in completed problem "
            "records and explicit terminal helper failures recorded in failed runs. "
            "`valid-only` percentages use the three valid response choices as the "
            "denominator; `incl. failures` percentages use valid plus failed requests.",
            "",
            "## Ellis-aligned assistance-efficiency metric",
            "",
            f"Adapted DPR proxy: normal {dpr_effect['normal']:.4f}, empowered {dpr_effect['empowered']:.4f}, "
            f"difference {dpr_effect['difference_empowered_minus_normal']:+.4f} "
            f"(run-cluster bootstrap 95% CI {dpr_effect['difference_ci95_low_run_cluster_bootstrap']:+.4f} to "
            f"{dpr_effect['difference_ci95_high_run_cluster_bootstrap']:+.4f}).",
            "",
            "The proxy follows Ellis et al.'s gamma=0.999, read-weight=0.1, and write-weight=0.5, but uses a "
            "frozen dependency-free lexical token counter. Historical direct-code responses did not retain the "
            "full inserted completion in Selenium action history, so this value is not an exact reproduction of DPR.",
            "",
            "Acceptance rate is not reported because this interface did not record an explicit accept/reject action. "
            "A helper request is not treated as acceptance.",
            "",
            "## Interpretation limits",
            "",
            "These are exploratory pilot results. Problem rows are repeated simulations from the same model, "
            "not independent human participants.",
            "",
            "The condition is assigned by five-problem block, so task difficulty and period/order effects must be "
            "kept in the analysis. The problem-by-condition CSV is provided to diagnose those effects.",
            "Performance preservation is not claimed: no noninferiority margin was preregistered, and a "
            "non-significant difference is not evidence of equivalence.",
        ]
    )
    (args.output / "report.md").write_text("\n".join(report) + "\n", encoding="utf-8")
    machine_summary = {
        "run_count": len(runs),
        "problem_count": len(problems),
        "assignments": dict(Counter(run["block_order"] for run in runs)),
        "conditions": condition_rows,
        "ellis_aligned_effects": ellis_rows,
        "model_level_analysis": {
            "assistant_model_count": len(assistant_models),
            "condition_summary_file": "model_level_condition_summary.csv",
            "effects_file": "model_level_effects.csv",
            "report_file": "model_level_report.md",
        },
        "failed_run_analysis": {
            "output_directory": str(failure_output),
            "terminal_helper_request_failures_by_condition": dict(
                failed_helpers_by_condition
            ),
            **failure_summary,
        },
        "acceptance_rate": {"available": False, "reason": "No explicit accept/reject action was recorded."},
        "dpr": {
            "exact_available": False,
            "proxy_reported": True,
            "gamma": GAMMA,
            "read_weight": READ_WEIGHT,
            "write_weight": WRITE_WEIGHT,
            "tokenizer": "regex lexical proxy: \\w+|[^\\w\\s]",
        },
        "noninferiority": {"performed": False, "reason": "No preregistered margin."},
        "warnings": warnings,
    }
    (args.output / "summary.json").write_text(
        json.dumps(json_safe(machine_summary), indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )

    print(f"Analyzed {len(runs)} completed runs ({len(problems)} problem attempts).")
    print(f"Report: {args.output / 'report.md'}")
    print(f"Tidy data: {args.output / 'problem_level.csv'}")
    print(f"Failed-run report: {failure_output / 'report.md'}")
    if warnings:
        print(f"Warnings: {len(warnings)} (see summary.json)")
    if not args.skip_inferential:
        run_inferential_analyses(args.output)


if __name__ == "__main__":
    main()
