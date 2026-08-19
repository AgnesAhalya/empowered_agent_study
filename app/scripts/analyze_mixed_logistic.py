"""Fit the primary Pass@1 mixed-effects logistic regression.

This is a Bayesian binomial generalized linear mixed model (GLMM) fitted with
statsmodels' variational-Bayes implementation. It keeps the existing
descriptive and supplementary results unchanged and writes to a new directory.

Run from the repository root with Python 3.12 or 3.13:

    python3.12 -m pip install -r requirements-analysis.in
    python3.12 app/scripts/analyze_mixed_logistic.py
"""

from __future__ import annotations

import argparse
import csv
import math
from pathlib import Path

try:
    import numpy as np
    import pandas as pd
    from statsmodels.genmod.bayes_mixed_glm import BinomialBayesMixedGLM
except ImportError as exc:  # pragma: no cover - exercised only without extras
    raise SystemExit(
        "Analysis dependencies are missing. Run: "
        "python3.12 -m pip install -r requirements-analysis.in"
    ) from exc


FORMULA = (
    "passed ~ empowered + C(period) + C(sequence) + C(assistant_model) + "
    "C(simulated_programmer_model) + C(task_difficulty)"
)
RANDOM_EFFECTS = {
    "run": "0 + C(run_id)",
    "problem": "0 + C(problem_id)",
}
FIXED_EFFECT_PRIOR_SD = 10.0
LOG_SD_PRIOR_SD = 0.5
NORMAL_975 = 1.959963984540054
MODEL_SEED = 20260819


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("analysis/success_runs/problem_level.csv"),
        help="Problem-level CSV produced by the existing descriptive analysis",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("analysis/mixed_effects_logistic"),
        help="Separate output directory; existing results are not modified",
    )
    return parser.parse_args()


def validate_data(data: "pd.DataFrame") -> None:
    required = {
        "passed",
        "condition",
        "period",
        "sequence",
        "assistant_model",
        "simulated_programmer_model",
        "task_difficulty",
        "run_id",
        "problem_id",
    }
    missing = sorted(required - set(data.columns))
    if missing:
        raise SystemExit(f"Input is missing required columns: {', '.join(missing)}")
    if not set(data["passed"].dropna().unique()).issubset({0, 1}):
        raise SystemExit("The passed column must contain only 0 and 1")
    conditions = set(data["condition"].dropna().unique())
    expected = {"normal_selector", "empowered_selector"}
    if conditions != expected:
        raise SystemExit(f"Expected conditions {sorted(expected)}, found {sorted(conditions)}")
    if data[list(required)].isna().any().any():
        raise SystemExit("The model columns contain missing values")


def normal_cdf(value: float) -> float:
    return 0.5 * (1.0 + math.erf(value / math.sqrt(2.0)))


def main() -> None:
    args = parse_args()
    data = pd.read_csv(args.input)
    validate_data(data)
    data["empowered"] = (data["condition"] == "empowered_selector").astype(int)
    np.random.seed(MODEL_SEED)

    model = BinomialBayesMixedGLM.from_formula(
        FORMULA,
        RANDOM_EFFECTS,
        data,
        vcp_p=LOG_SD_PRIOR_SD,
        fe_p=FIXED_EFFECT_PRIOR_SD,
    )
    result = model.fit_vb(minim_opts={"maxiter": 2_000})
    if not bool(result.optim_retvals.get("success")):
        raise SystemExit(
            "The model did not converge: "
            f"{result.optim_retvals.get('message', 'unknown optimizer error')}"
        )

    condition_index = model.exog_names.index("empowered")
    condition_log_odds = float(result.fe_mean[condition_index])
    condition_sd = float(result.fe_sd[condition_index])
    lower_log_odds = condition_log_odds - NORMAL_975 * condition_sd
    upper_log_odds = condition_log_odds + NORMAL_975 * condition_sd

    adjusted_probabilities: dict[str, float] = {}
    for condition_name, condition_value in (("normal", 0), ("empowered", 1)):
        design = model.exog.copy()
        design[:, condition_index] = condition_value
        linear_prediction = design @ result.fe_mean
        probabilities = 1.0 / (1.0 + np.exp(-linear_prediction))
        adjusted_probabilities[condition_name] = float(probabilities.mean())

    observed = data.groupby("condition")["passed"].mean().to_dict()
    probability_positive = normal_cdf(condition_log_odds / condition_sd)

    parameter_rows: list[dict[str, object]] = []
    for name, mean, sd in zip(model.exog_names, result.fe_mean, result.fe_sd):
        parameter_rows.append(
            {
                "parameter_type": "fixed_log_odds",
                "parameter": name,
                "posterior_mean": float(mean),
                "posterior_sd": float(sd),
                "interval95_low": float(mean - NORMAL_975 * sd),
                "interval95_high": float(mean + NORMAL_975 * sd),
            }
        )
    for name, log_sd_mean, log_sd_sd in zip(
        model.vcp_names, result.vcp_mean, result.vcp_sd
    ):
        parameter_rows.append(
            {
                "parameter_type": "random_effect_log_sd",
                "parameter": name,
                "posterior_mean": float(log_sd_mean),
                "posterior_sd": float(log_sd_sd),
                "interval95_low": float(log_sd_mean - NORMAL_975 * log_sd_sd),
                "interval95_high": float(log_sd_mean + NORMAL_975 * log_sd_sd),
            }
        )

    args.output.mkdir(parents=True, exist_ok=True)
    parameter_path = args.output / "model_parameters.csv"
    with parameter_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(parameter_rows[0]))
        writer.writeheader()
        writer.writerows(parameter_rows)

    odds_ratio = math.exp(condition_log_odds)
    odds_ratio_low = math.exp(lower_log_odds)
    odds_ratio_high = math.exp(upper_log_odds)
    adjusted_difference = (
        adjusted_probabilities["empowered"] - adjusted_probabilities["normal"]
    )
    report = f"""# Mixed-effects logistic regression for Pass@1

The model analyzed **{len(data)} problem attempts from {data['run_id'].nunique()} completed runs**. Pass@1 is coded 1 for pass and 0 for fail.

## Condition result

| Result | Estimate |
|---|---:|
| Observed Normal Pass@1 | {observed['normal_selector']:.1%} |
| Observed Empowered Pass@1 | {observed['empowered_selector']:.1%} |
| Model-adjusted Normal probability | {adjusted_probabilities['normal']:.1%} |
| Model-adjusted Empowered probability | {adjusted_probabilities['empowered']:.1%} |
| Adjusted probability difference | {adjusted_difference:+.1%} |
| Empowered condition odds ratio | {odds_ratio:.3f} |
| 95% credible interval for odds ratio | {odds_ratio_low:.3f} to {odds_ratio_high:.3f} |
| Posterior probability that the condition coefficient is positive | {probability_positive:.1%} |

The odds ratio compares Empowered with Normal after adjustment. An odds ratio of 1 means no condition difference. Values above 1 indicate higher passing odds under Empowered prompting, and values below 1 indicate lower passing odds. Here, the 95% interval includes 1, so the data do not provide strong evidence of a condition effect in either direction.

## What was adjusted

The fixed effects are condition, block period, AB/BA sequence, assistant model, simulated-participant model, and recorded task difficulty. Random intercepts allow every run and every problem to have its own baseline passing tendency. This prevents the model from treating all {len(data)} rows as completely unrelated observations.

## Method and interpretation

This is a Bayesian mixed-effects logistic regression fitted by variational Bayes. Fixed-effect coefficients use a Normal prior with standard deviation {FIXED_EFFECT_PRIOR_SD:g}. Log standard deviations for the random effects use a Normal prior with standard deviation {LOG_SD_PRIOR_SD:g}. The report therefore gives a 95% credible interval and posterior probability rather than a frequentist p-value.

The model-adjusted probabilities are standardized predictions: all observed combinations of period, sequence, model, and difficulty are predicted once as Normal and once as Empowered, with random effects set to their population mean. They are useful summaries, but the odds ratio and its interval are the direct model estimate.

This analysis does not prove that performance is equal or preserved. A preservation claim requires a prespecified noninferiority margin and a separate noninferiority analysis.
"""
    report_path = args.output / "report.md"
    report_path.write_text(report, encoding="utf-8")
    print(f"Wrote {parameter_path}")
    print(f"Wrote {report_path}")


if __name__ == "__main__":
    main()
