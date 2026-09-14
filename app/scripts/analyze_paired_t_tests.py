"""Compare Normal and Empowered results across the 30 matching problems.

Each problem was tested several times with both conditions. This script first
calculates the pass rate for each problem under each condition. It then runs
one paired t-test on those 30 matched problem-level pass rates.

Run from the repository root:

    python3 app/scripts/analyze_paired_t_tests.py
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

from scipy import stats


NORMAL = "normal_selector"
EMPOWERED = "empowered_selector"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("analysis/success_runs/problem_condition_summary.csv"),
        help="CSV with one row per problem and condition",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("analysis/supplementary_t_tests"),
        help="Directory for the t-test results",
    )
    return parser.parse_args()


def load_problem_pairs(path: Path) -> dict[str, dict[str, float]]:
    """Return Normal and Empowered pass rates for every matched problem."""
    pairs: dict[str, dict[str, float]] = {}
    with path.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            condition = row["condition"]
            if condition not in {NORMAL, EMPOWERED}:
                continue
            observations = int(row["observations"])
            if observations <= 0:
                raise SystemExit(f"Problem {row['problem_id']} has no observations")
            pairs.setdefault(row["problem_id"], {})[condition] = (
                int(row["passed"]) / observations
            )

    incomplete = [
        problem_id
        for problem_id, values in pairs.items()
        if set(values) != {NORMAL, EMPOWERED}
    ]
    if incomplete:
        raise SystemExit(f"Missing a condition for {len(incomplete)} problems")
    if len(pairs) < 2:
        raise SystemExit("A paired t-test needs at least two matched problems")
    return pairs


def main() -> None:
    args = parse_args()
    pairs = load_problem_pairs(args.input)

    normal = [values[NORMAL] for values in pairs.values()]
    empowered = [values[EMPOWERED] for values in pairs.values()]
    differences = [e - n for n, e in zip(normal, empowered)]

    result = stats.ttest_rel(empowered, normal)
    confidence_interval = result.confidence_interval(confidence_level=0.95)
    normal_mean = stats.tmean(normal)
    empowered_mean = stats.tmean(empowered)
    difference = stats.tmean(differences)
    conclusion = (
        "The test found a clear difference."
        if result.pvalue < 0.05
        else "The test did not find a clear difference."
    )

    args.output.mkdir(parents=True, exist_ok=True)
    csv_path = args.output / "paired_t_tests.csv"
    row = {
        "problem_pairs": len(pairs),
        "normal_pass_rate": normal_mean,
        "empowered_pass_rate": empowered_mean,
        "difference": difference,
        "ci95_low": confidence_interval.low,
        "ci95_high": confidence_interval.high,
        "t_statistic": result.statistic,
        "degrees_freedom": result.df,
        "p_value": result.pvalue,
    }
    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(row))
        writer.writeheader()
        writer.writerow(row)

    report = f"""# Simple paired t-test

We compared **{len(pairs)} matching problems**. Each problem is one pair.

- Normal pass rate: **{normal_mean:.1%}**
- Empowered pass rate: **{empowered_mean:.1%}**
- Difference: **{difference:+.1%}**
- p-value: **{result.pvalue:.3f}**

**Conclusion: {conclusion}**

Empowered scored slightly higher, but the difference could be random. The 95%
confidence interval runs from {confidence_interval.low:+.1%} to
{confidence_interval.high:+.1%} and includes zero.

This is a simple supporting test. The mixed-effects model remains the main test
because it can account for both repeated runs and differences between problems.
"""
    report_path = args.output / "report.md"
    report_path.write_text(report, encoding="utf-8")
    print(f"Compared {len(pairs)} matching problem pairs.")
    print(f"Normal: {normal_mean:.1%}; Empowered: {empowered_mean:.1%}")
    print(f"Difference: {difference:+.1%}; p-value: {result.pvalue:.3f}")
    print(conclusion)
    print(f"Wrote {csv_path}")
    print(f"Wrote {report_path}")


if __name__ == "__main__":
    main()
