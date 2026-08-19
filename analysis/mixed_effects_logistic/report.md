# Mixed-effects logistic regression for Pass@1

The model analyzed **800 problem attempts from 80 completed runs**. Pass@1 is coded 1 for pass and 0 for fail.

## Condition result

| Result | Estimate |
|---|---:|
| Observed Normal Pass@1 | 75.0% |
| Observed Empowered Pass@1 | 75.5% |
| Model-adjusted Normal probability | 75.8% |
| Model-adjusted Empowered probability | 77.8% |
| Adjusted probability difference | +2.0% |
| Empowered condition odds ratio | 1.215 |
| 95% credible interval for odds ratio | 0.888 to 1.662 |
| Posterior probability that the condition coefficient is positive | 88.8% |

The odds ratio compares Empowered with Normal after adjustment. An odds ratio of 1 means no condition difference. Values above 1 indicate higher passing odds under Empowered prompting, and values below 1 indicate lower passing odds. Here, the 95% interval includes 1, so the data do not provide strong evidence of a condition effect in either direction.

## What was adjusted

The fixed effects are condition, block period, AB/BA sequence, assistant model, simulated-participant model, and recorded task difficulty. Random intercepts allow every run and every problem to have its own baseline passing tendency. This prevents the model from treating all 800 rows as completely unrelated observations.

## Method and interpretation

This is a Bayesian mixed-effects logistic regression fitted by variational Bayes. Fixed-effect coefficients use a Normal prior with standard deviation 10. Log standard deviations for the random effects use a Normal prior with standard deviation 0.5. The report therefore gives a 95% credible interval and posterior probability rather than a frequentist p-value.

The model-adjusted probabilities are standardized predictions: all observed combinations of period, sequence, model, and difficulty are predicted once as Normal and once as Empowered, with random effects set to their population mean. They are useful summaries, but the odds ratio and its interval are the direct model estimate.

This analysis does not prove that performance is equal or preserved. A preservation claim requires a prespecified noninferiority margin and a separate noninferiority analysis.
