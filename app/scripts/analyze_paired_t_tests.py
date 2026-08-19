"""Run supplementary paired t-tests without changing the main analysis.

The input contains one Normal row and one Empowered row for every completed
run. The script forms Empowered-minus-Normal differences within each run and
writes its output to a separate supplementary directory.

Run from the repository root:

    python3 app/scripts/analyze_paired_t_tests.py

Only the Python standard library is required.
"""

from __future__ import annotations

import argparse
import csv
import math
import statistics
from pathlib import Path
from typing import Callable


NORMAL = "normal_selector"
EMPOWERED = "empowered_selector"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("analysis/success_runs/run_condition_summary.csv"),
        help="Run-condition CSV produced by the main analysis",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("analysis/supplementary_t_tests"),
        help="Separate output directory (existing main results are untouched)",
    )
    return parser.parse_args()


def continued_beta_fraction(a: float, b: float, x: float) -> float:
    """Evaluate the continued fraction used by regularized incomplete beta."""
    maximum_iterations = 200
    epsilon = 3e-14
    floor = 1e-300
    qab = a + b
    qap = a + 1.0
    qam = a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    d = floor if abs(d) < floor else d
    d = 1.0 / d
    result = d

    for iteration in range(1, maximum_iterations + 1):
        twice = 2 * iteration
        coefficient = iteration * (b - iteration) * x / (
            (qam + twice) * (a + twice)
        )
        d = 1.0 + coefficient * d
        d = floor if abs(d) < floor else d
        c = 1.0 + coefficient / c
        c = floor if abs(c) < floor else c
        d = 1.0 / d
        result *= d * c

        coefficient = -(a + iteration) * (qab + iteration) * x / (
            (a + twice) * (qap + twice)
        )
        d = 1.0 + coefficient * d
        d = floor if abs(d) < floor else d
        c = 1.0 + coefficient / c
        c = floor if abs(c) < floor else c
        d = 1.0 / d
        change = d * c
        result *= change
        if abs(change - 1.0) < epsilon:
            return result

    raise ArithmeticError("Incomplete-beta calculation did not converge")


def regularized_incomplete_beta(x: float, a: float, b: float) -> float:
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    front = math.exp(
        math.lgamma(a + b)
        - math.lgamma(a)
        - math.lgamma(b)
        + a * math.log(x)
        + b * math.log1p(-x)
    )
    if x < (a + 1.0) / (a + b + 2.0):
        return front * continued_beta_fraction(a, b, x) / a
    return 1.0 - front * continued_beta_fraction(b, a, 1.0 - x) / b


def two_sided_t_p_value(t_statistic: float, degrees_freedom: int) -> float:
    """Return the exact two-sided Student t p-value."""
    if math.isinf(t_statistic):
        return 0.0
    x = degrees_freedom / (degrees_freedom + t_statistic * t_statistic)
    return regularized_incomplete_beta(x, degrees_freedom / 2.0, 0.5)


def t_critical_975(degrees_freedom: int) -> float:
    """Find the two-sided 95% Student t critical value by bisection."""
    lower, upper = 0.0, 20.0
    for _ in range(100):
        middle = (lower + upper) / 2.0
        if two_sided_t_p_value(middle, degrees_freedom) > 0.05:
            lower = middle
        else:
            upper = middle
    return (lower + upper) / 2.0


def paired_t_test(differences: list[float]) -> dict[str, float | int]:
    count = len(differences)
    if count < 2:
        raise ValueError("A paired t-test needs at least two complete pairs")
    mean_difference = statistics.mean(differences)
    sd_difference = statistics.stdev(differences)
    standard_error = sd_difference / math.sqrt(count)
    if standard_error == 0:
        t_statistic = math.copysign(math.inf, mean_difference) if mean_difference else 0.0
    else:
        t_statistic = mean_difference / standard_error
    degrees_freedom = count - 1
    critical = t_critical_975(degrees_freedom)
    return {
        "pairs": count,
        "mean_difference": mean_difference,
        "sd_difference": sd_difference,
        "standard_error": standard_error,
        "ci95_low": mean_difference - critical * standard_error,
        "ci95_high": mean_difference + critical * standard_error,
        "t_statistic": t_statistic,
        "degrees_freedom": degrees_freedom,
        "p_value_two_sided": two_sided_t_p_value(t_statistic, degrees_freedom),
        "cohens_dz": mean_difference / sd_difference if sd_difference else math.nan,
    }


def finite_float(value: str) -> float:
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"Expected a finite number, received {value!r}")
    return number


def load_pairs(path: Path) -> dict[str, dict[str, dict[str, str]]]:
    pairs: dict[str, dict[str, dict[str, str]]] = {}
    with path.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            condition = row["condition"]
            if condition not in {NORMAL, EMPOWERED}:
                continue
            pairs.setdefault(row["run_id"], {})[condition] = row
    incomplete = [
        run_id
        for run_id, rows in pairs.items()
        if set(rows) != {NORMAL, EMPOWERED}
    ]
    if incomplete:
        raise SystemExit(f"Incomplete condition pairs for {len(incomplete)} runs")
    if not pairs:
        raise SystemExit(f"No complete run pairs found in {path}")
    return pairs


def per_problem(field: str) -> Callable[[dict[str, str]], float]:
    return lambda row: finite_float(row[field]) / finite_float(row["problems"])


METRICS: tuple[tuple[str, str, Callable[[dict[str, str]], float]], ...] = (
    ("success_rate", "Pass@1 proportion", lambda row: finite_float(row["success_rate"])),
    ("helper_requests", "Helper requests per problem", per_problem("helper_requests")),
    ("steps_used", "Steps per problem", per_problem("steps_used")),
    ("duration_seconds", "Seconds per problem", per_problem("duration_seconds")),
    (
        "adapted_dpr_proxy",
        "Adapted DPR proxy",
        lambda row: finite_float(row["adapted_dpr_proxy_mean"]),
    ),
)


def format_number(value: float | int, digits: int = 4) -> str:
    if isinstance(value, int):
        return str(value)
    return f"{value:.{digits}f}"


def main() -> None:
    args = parse_args()
    pairs = load_pairs(args.input)
    rows: list[dict[str, str | float | int]] = []

    for metric, label, extractor in METRICS:
        normal_values = []
        empowered_values = []
        for condition_rows in pairs.values():
            normal_values.append(extractor(condition_rows[NORMAL]))
            empowered_values.append(extractor(condition_rows[EMPOWERED]))
        differences = [
            empowered - normal
            for normal, empowered in zip(normal_values, empowered_values)
        ]
        result = paired_t_test(differences)
        rows.append(
            {
                "metric": metric,
                "label": label,
                "normal_mean": statistics.mean(normal_values),
                "empowered_mean": statistics.mean(empowered_values),
                **result,
            }
        )

    args.output.mkdir(parents=True, exist_ok=True)
    csv_path = args.output / "paired_t_tests.csv"
    fieldnames = list(rows[0])
    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    report_lines = [
        "# Supplementary paired t-tests",
        "",
        (
            f"This analysis contains **{len(pairs)} paired completed runs**. "
            "Each difference is Empowered minus Normal within the same run."
        ),
        "",
        "| Outcome | Normal mean | Empowered mean | Difference (95% CI) | t(df) | p | Cohen's dz |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for row in rows:
        report_lines.append(
            f"| {row['label']} | {format_number(row['normal_mean'])} | "
            f"{format_number(row['empowered_mean'])} | "
            f"{format_number(row['mean_difference'])} "
            f"({format_number(row['ci95_low'])} to {format_number(row['ci95_high'])}) | "
            f"{format_number(row['t_statistic'], 3)} ({row['degrees_freedom']}) | "
            f"{format_number(row['p_value_two_sided'], 4)} | "
            f"{format_number(row['cohens_dz'], 3)} |"
        )
    report_lines.extend(
        [
            "",
            "## What the calculation does",
            "",
            "For every run, the script calculates the outcome under Empowered prompting "
            "minus the outcome under Normal prompting. It then asks whether the average "
            "of those paired differences is distinguishable from zero under a Student "
            "t distribution. A positive value favors Empowered for that outcome; whether "
            "that is desirable depends on the outcome (for example, less time may be better).",
            "",
            "The 95% confidence interval shows the range of mean differences reasonably "
            "compatible with this test. The p-value measures evidence against a zero mean "
            "difference; it does not measure the size or importance of the effect. Cohen's "
            "dz is the mean paired difference divided by the standard deviation of the "
            "paired differences.",
            "",
            "## Important limitation",
            "",
            "These tests are supplementary. The Pass@1 t-test uses run-level proportions, "
            "while the original outcome is pass/fail. It also does not fully adjust for "
            "problem, period, sequence, model, or task difficulty. The primary Pass@1 test "
            "should therefore be a mixed-effects logistic regression. Secondary p-values "
            "are exploratory and are not corrected here for testing several outcomes.",
            "",
            "A non-significant result does not prove that the conditions are equal. A "
            "performance-preservation claim requires a prespecified noninferiority margin "
            "and a noninferiority analysis.",
        ]
    )
    (args.output / "report.md").write_text("\n".join(report_lines) + "\n", encoding="utf-8")
    print(f"Wrote {csv_path}")
    print(f"Wrote {args.output / 'report.md'}")


if __name__ == "__main__":
    main()
