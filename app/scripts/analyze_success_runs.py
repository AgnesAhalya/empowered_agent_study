"""Analyze completed Phase 1 empowerment-study runs.

This script uses only the Python standard library. It reads the authoritative
``result.jsonl`` files, writes tidy CSV extracts, and performs a balanced exact
randomization test that respects the run-level AB/BA assignment.

Run from the repository root:

    python3 app/scripts/analyze_success_runs.py
"""

from __future__ import annotations

import argparse
import csv
import itertools
import json
import math
import statistics
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Iterable, Sequence


CONDITIONS = ("normal_selector", "empowered_selector")
OPTIONS = ("concept_suggestion", "code_suggestion", "direct_code")
COUNT_METRICS = ("passed", "helper_requests", "steps_used", "test_runs", "duration_seconds")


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
    return parser.parse_args()


def mean(values: Sequence[float]) -> float:
    return statistics.mean(values) if values else math.nan


def median(values: Sequence[float]) -> float:
    return statistics.median(values) if values else math.nan


def sample_sd(values: Sequence[float]) -> float:
    return statistics.stdev(values) if len(values) > 1 else math.nan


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


def load_runs(input_dir: Path) -> tuple[list[dict[str, Any]], list[str]]:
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
            response_lengths = [
                int(action.get("assistant_response_length", len(action.get("assistant_response", ""))))
                for action in row.get("action_history", [])
                if action.get("action") == "ask_helper"
            ]
            option_counts = {option: int(row.get("option_counts", {}).get(option, 0)) for option in OPTIONS}
            helper_requests = int(row.get("helper_requests", 0))
            if sum(option_counts.values()) != helper_requests:
                warnings.append(
                    f"{path}: {row.get('problem_id')} has {helper_requests} helper requests "
                    f"but {sum(option_counts.values())} recorded response options"
                )
            problem_rows.append(
                {
                    "run_id": start["run_id"],
                    "source_file": str(path),
                    "block_order": start.get("block_order", ""),
                    "problem_position": int(row.get("problem_position", row.get("problem_index", 0))),
                    "block": 1 if int(row.get("problem_index", 0)) <= expected_count / 2 else 2,
                    "condition": row.get("method"),
                    "problem_id": row.get("problem_id", ""),
                    "problem_title": row.get("problem_title", ""),
                    "passed": int(bool(row.get("passed"))),
                    "helper_requests": helper_requests,
                    "steps_used": int(row.get("steps_used", 0)),
                    "test_runs": int(row.get("test_runs", 0)),
                    "duration_seconds": duration_seconds(row["started_at"], row["finished_at"]),
                    **option_counts,
                    "response_count": len(response_lengths),
                    "response_characters": sum(response_lengths),
                    "response_lengths": response_lengths,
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
    return result


def exact_balanced_randomization_test(
    runs: Sequence[dict[str, Any]], statistic: Callable[[Sequence[bool]], float]
) -> tuple[float, float, int]:
    """Return observed statistic and exact two-sided p under balanced AB/BA assignment.

    A True assignment means empowered is assigned to Block 1 (BA). The test
    enumerates assignments with the observed number of BA runs. This preserves
    the experiment's randomized-counterbalancing unit instead of treating the
    60 problem rows as independent participants.
    """
    observed = [run["block_order"] == "BA" for run in runs]
    observed_statistic = statistic(observed)
    ba_count = sum(observed)
    null_statistics: list[float] = []
    for empowered_block_1_indices in itertools.combinations(range(len(runs)), ba_count):
        chosen = set(empowered_block_1_indices)
        null_statistics.append(statistic([index in chosen for index in range(len(runs))]))
    tolerance = 1e-12
    extreme = sum(abs(value) + tolerance >= abs(observed_statistic) for value in null_statistics)
    return observed_statistic, extreme / len(null_statistics), len(null_statistics)


def make_statistic(runs: Sequence[dict[str, Any]], metric: str) -> Callable[[Sequence[bool]], float]:
    block_totals = [
        {
            block: aggregate(row for row in run["problems"] if row["block"] == block)
            for block in (1, 2)
        }
        for run in runs
    ]

    def statistic(assignments: Sequence[bool]) -> float:
        empowered = 0.0
        normal = 0.0
        for index, empowered_is_block_1 in enumerate(assignments):
            empowered_block = 1 if empowered_is_block_1 else 2
            normal_block = 2 if empowered_is_block_1 else 1
            empowered += block_totals[index][empowered_block][metric]
            normal += block_totals[index][normal_block][metric]
        return (empowered - normal) / len(runs)

    return statistic


def make_option_share_statistic(
    runs: Sequence[dict[str, Any]], option: str
) -> Callable[[Sequence[bool]], float]:
    block_totals = [
        {
            block: aggregate(row for row in run["problems"] if row["block"] == block)
            for block in (1, 2)
        }
        for run in runs
    ]

    def statistic(assignments: Sequence[bool]) -> float:
        counts = {"empowered": 0.0, "normal": 0.0}
        totals = {"empowered": 0.0, "normal": 0.0}
        for index, empowered_is_block_1 in enumerate(assignments):
            assignment = {
                "empowered": 1 if empowered_is_block_1 else 2,
                "normal": 2 if empowered_is_block_1 else 1,
            }
            for condition, block in assignment.items():
                counts[condition] += block_totals[index][block][option]
                totals[condition] += block_totals[index][block]["helper_requests"]
        empowered_share = counts["empowered"] / totals["empowered"] if totals["empowered"] else 0.0
        normal_share = counts["normal"] / totals["normal"] if totals["normal"] else 0.0
        return empowered_share - normal_share

    return statistic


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
    runs, warnings = load_runs(args.input)
    args.output.mkdir(parents=True, exist_ok=True)
    problems = [row for run in runs for row in run["problems"]]

    problem_fields = [
        "run_id", "source_file", "block_order", "problem_position", "block", "condition",
        "problem_id", "problem_title", "passed", "helper_requests", "steps_used", "test_runs",
        "duration_seconds", *OPTIONS, "response_count", "response_characters",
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
                    "mean_response_characters": (
                        totals["response_characters"] / totals["response_count"]
                        if totals["response_count"] else math.nan
                    ),
                }
            )
    run_condition_fields = [
        "run_id", "block_order", "condition", "problems", *COUNT_METRICS, *OPTIONS,
        "response_count", "response_characters", "success_rate", "mean_response_characters",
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
                "helper_requests": int(totals["helper_requests"]),
                "helper_requests_mean_per_problem": mean([row["helper_requests"] for row in rows]),
                "helper_requests_median_per_problem": median([row["helper_requests"] for row in rows]),
                "steps_mean_per_problem": mean([row["steps_used"] for row in rows]),
                "duration_mean_seconds": mean([row["duration_seconds"] for row in rows]),
                "duration_median_seconds": median([row["duration_seconds"] for row in rows]),
                "response_length_mean_characters": mean(lengths),
                "response_length_sd_characters": sample_sd(lengths),
                "response_length_median_characters": median(lengths),
                **{option: int(totals[option]) for option in OPTIONS},
            }
        )
    condition_fields = list(condition_rows[0])
    write_csv(args.output / "condition_summary.csv", condition_rows, condition_fields)

    test_rows: list[dict[str, Any]] = []
    for metric in COUNT_METRICS:
        observed, p_value, assignments = exact_balanced_randomization_test(
            runs, make_statistic(runs, metric)
        )
        test_rows.append(
            {
                "outcome": metric,
                "effect_definition": "mean empowered total per run minus mean normal total per run",
                "observed_effect": observed,
                "exact_two_sided_p": p_value,
                "enumerated_balanced_assignments": assignments,
            }
        )
    for option in OPTIONS:
        observed, p_value, assignments = exact_balanced_randomization_test(
            runs, make_option_share_statistic(runs, option)
        )
        test_rows.append(
            {
                "outcome": f"{option}_share",
                "effect_definition": "empowered share minus normal share among helper responses",
                "observed_effect": observed,
                "exact_two_sided_p": p_value,
                "enumerated_balanced_assignments": assignments,
            }
        )
    write_csv(args.output / "exact_randomization_tests.csv", test_rows, list(test_rows[0]))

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

    normal = next(row for row in condition_rows if row["condition"] == "normal_selector")
    empowered = next(row for row in condition_rows if row["condition"] == "empowered_selector")
    test_lookup = {row["outcome"]: row for row in test_rows}
    report = [
        "# Empowerment study: completed-run analysis",
        "",
        f"Analyzed **{len(runs)} completed runs** and **{len(problems)} problem attempts**. "
        f"There were {sum(run['block_order'] == 'AB' for run in runs)} AB and "
        f"{sum(run['block_order'] == 'BA' for run in runs)} BA assignments.",
        "",
        "## Main descriptive results",
        "",
        "| Outcome | Normal | Empowered | Empowered − normal | Exact p |",
        "|---|---:|---:|---:|---:|",
        (
            f"| Passed problems | {normal['passed']}/{normal['problems']} "
            f"({normal['success_rate']:.1%}) | {empowered['passed']}/{empowered['problems']} "
            f"({empowered['success_rate']:.1%}) | "
            f"{test_lookup['passed']['observed_effect']:+.2f} passed/run | "
            f"{test_lookup['passed']['exact_two_sided_p']:.3f} |"
        ),
        (
            f"| Helper requests | {normal['helper_requests']} | {empowered['helper_requests']} | "
            f"{test_lookup['helper_requests']['observed_effect']:+.2f}/run | "
            f"{test_lookup['helper_requests']['exact_two_sided_p']:.3f} |"
        ),
        (
            f"| Steps | {sum(row['steps_used'] for row in problems if row['condition'] == 'normal_selector'):.0f} | "
            f"{sum(row['steps_used'] for row in problems if row['condition'] == 'empowered_selector'):.0f} | "
            f"{test_lookup['steps_used']['observed_effect']:+.2f}/run | "
            f"{test_lookup['steps_used']['exact_two_sided_p']:.3f} |"
        ),
        (
            f"| Task time | {sum(row['duration_seconds'] for row in problems if row['condition'] == 'normal_selector'):.0f}s | "
            f"{sum(row['duration_seconds'] for row in problems if row['condition'] == 'empowered_selector'):.0f}s | "
            f"{test_lookup['duration_seconds']['observed_effect']:+.1f}s/run | "
            f"{test_lookup['duration_seconds']['exact_two_sided_p']:.3f} |"
        ),
        "",
        "Success-rate Wilson 95% intervals: "
        f"normal {normal['success_rate_ci95_low']:.1%}–{normal['success_rate_ci95_high']:.1%}; "
        f"empowered {empowered['success_rate_ci95_low']:.1%}–{empowered['success_rate_ci95_high']:.1%}.",
        "",
        "## Assistant intervention choices",
        "",
        "| Choice | Normal | Empowered | Share difference | Exact p |",
        "|---|---:|---:|---:|---:|",
    ]
    for option in OPTIONS:
        normal_share = normal[option] / normal["helper_requests"] if normal["helper_requests"] else 0
        empowered_share = empowered[option] / empowered["helper_requests"] if empowered["helper_requests"] else 0
        test = test_lookup[f"{option}_share"]
        report.append(
            f"| {option} | {normal[option]} ({normal_share:.1%}) | "
            f"{empowered[option]} ({empowered_share:.1%}) | "
            f"{test['observed_effect']:+.1%} | {test['exact_two_sided_p']:.3f} |"
        )
    report.extend(
        [
            "",
            "## Interpretation limits",
            "",
            "These are exploratory pilot results. The exact test treats the randomized AB/BA run assignment "
            "as the experimental unit and enumerates all balanced assignments. With only six runs, p-values "
            "are coarse and statistical power is low. Problem rows are repeated simulations from the same model, "
            "not 60 independent human participants. Do not interpret a non-significant result as equivalence.",
            "",
            "The condition is assigned by five-problem block, so task difficulty and period/order effects must be "
            "kept in the analysis. The problem-by-condition CSV is provided to diagnose those effects.",
        ]
    )
    (args.output / "report.md").write_text("\n".join(report) + "\n", encoding="utf-8")
    machine_summary = {
        "run_count": len(runs),
        "problem_count": len(problems),
        "assignments": dict(Counter(run["block_order"] for run in runs)),
        "conditions": condition_rows,
        "exact_randomization_tests": test_rows,
        "warnings": warnings,
    }
    (args.output / "summary.json").write_text(
        json.dumps(json_safe(machine_summary), indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )

    print(f"Analyzed {len(runs)} completed runs ({len(problems)} problem attempts).")
    print(f"Report: {args.output / 'report.md'}")
    print(f"Tidy data: {args.output / 'problem_level.csv'}")
    if warnings:
        print(f"Warnings: {len(warnings)} (see summary.json)")


if __name__ == "__main__":
    main()
