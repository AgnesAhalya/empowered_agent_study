# Empowerment study: completed-run analysis

Analyzed **8 completed runs** and **80 problem attempts**. There were 4 AB and 4 BA assignments.

## Main descriptive results

| Outcome | Normal | Empowered | Empowered − normal | Exact p |
|---|---:|---:|---:|---:|
| Passed problems | 38/40 (95.0%) | 38/40 (95.0%) | +0.00 passed/run | 1.000 |
| Helper requests | 49 | 47 | -0.25/run | 0.943 |
| Steps | 189 | 180 | -1.12/run | 0.829 |
| Task time | 1568s | 1594s | +3.2s/run | 0.914 |

Success-rate Wilson 95% intervals: normal 83.5%–98.6%; empowered 83.5%–98.6%.

## Assistant intervention choices

| Choice | Normal | Empowered | Share difference | Exact p |
|---|---:|---:|---:|---:|
| concept_suggestion | 18 (36.7%) | 26 (55.3%) | +18.6% | 0.286 |
| code_suggestion | 27 (55.1%) | 17 (36.2%) | -18.9% | 0.200 |
| direct_code | 4 (8.2%) | 4 (8.5%) | +0.3% | 0.971 |

## Interpretation limits

These are exploratory pilot results. The exact test treats the randomized AB/BA run assignment as the experimental unit and enumerates all balanced assignments. With only six runs, p-values are coarse and statistical power is low. Problem rows are repeated simulations from the same model, not 60 independent human participants. Do not interpret a non-significant result as equivalence.

The condition is assigned by five-problem block, so task difficulty and period/order effects must be kept in the analysis. The problem-by-condition CSV is provided to diagnose those effects.
