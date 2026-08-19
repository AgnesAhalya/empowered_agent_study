# Supplementary paired t-tests

This analysis contains **80 paired completed runs**. Each difference is Empowered minus Normal within the same run.

| Outcome | Normal mean | Empowered mean | Difference (95% CI) | t(df) | p | Cohen's dz |
|---|---:|---:|---:|---:|---:|---:|
| Pass@1 proportion | 0.7500 | 0.7550 | 0.0050 (-0.0770 to 0.0870) | 0.121 (79) | 0.9037 | 0.014 |
| Helper requests per problem | 0.4725 | 0.4400 | -0.0325 (-0.2062 to 0.1412) | -0.372 (79) | 0.7105 | -0.042 |
| Steps per problem | 2.8525 | 2.7775 | -0.0750 (-0.5597 to 0.4097) | -0.308 (79) | 0.7589 | -0.034 |
| Seconds per problem | 119.2000 | 133.2375 | 14.0375 (-33.8496 to 61.9246) | 0.583 (79) | 0.5612 | 0.065 |
| Adapted DPR proxy | 0.7040 | 0.7110 | 0.0070 (-0.0739 to 0.0878) | 0.172 (79) | 0.8642 | 0.019 |

## What the calculation does

For every run, the script calculates the outcome under Empowered prompting minus the outcome under Normal prompting. It then asks whether the average of those paired differences is distinguishable from zero under a Student t distribution. A positive value favors Empowered for that outcome; whether that is desirable depends on the outcome (for example, less time may be better).

The 95% confidence interval shows the range of mean differences reasonably compatible with this test. The p-value measures evidence against a zero mean difference; it does not measure the size or importance of the effect. Cohen's dz is the mean paired difference divided by the standard deviation of the paired differences.

## Important limitation

These tests are supplementary. The Pass@1 t-test uses run-level proportions, while the original outcome is pass/fail. It also does not fully adjust for problem, period, sequence, model, or task difficulty. The primary Pass@1 test should therefore be a mixed-effects logistic regression. Secondary p-values are exploratory and are not corrected here for testing several outcomes.

A non-significant result does not prove that the conditions are equal. A performance-preservation claim requires a prespecified noninferiority margin and a noninferiority analysis.
