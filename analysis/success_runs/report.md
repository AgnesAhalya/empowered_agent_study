# Empowerment study: completed-run analysis

Analyzed **10 completed runs** and **100 problem attempts**. There were 4 AB and 6 BA assignments.
A separate failed-run analysis contains **7 failed runs**. They are not mixed into these completed-run estimates.
See `analysis/failed_runs/report.md` for technical failures and explicit unfinished-as-failure accounting.

## Main descriptive results

| Outcome | Normal | Empowered | Empowered − normal | Exact p |
|---|---:|---:|---:|---:|
| Passed problems | 46/50 (92.0%) | 46/50 (92.0%) | +0.00 passed/run | 1.000 |
| Helper requests | 87 | 57 | -3.00/run | 0.333 |
| Steps | 382 | 337 | -4.50/run | 0.838 |
| Task time | 6918s | 4831s | -208.7s/run | 0.390 |

Success-rate Wilson 95% intervals: normal 81.2%–96.8%; empowered 81.2%–96.8%.
Run-cluster bootstrap 95% CI for the Pass@1 difference (empowered − normal): -14.0% to +14.0%.

## Assistant intervention choices

| Choice | Normal | Empowered | Share difference (95% CI) | Exact p |
|---|---:|---:|---:|---:|
| concept_suggestion | 14 (16.1%) | 19 (33.3%) | +17.2% (-4.8% to +33.2%) | 0.105 |
| code_suggestion | 23 (26.4%) | 23 (40.4%) | +13.9% (-2.0% to +31.3%) | 0.171 |
| direct_code | 50 (57.5%) | 15 (26.3%) | -31.2% (-48.8% to -8.3%) | 0.014 |

## Ellis-aligned assistance-efficiency metric

Adapted DPR proxy: normal 0.8439, empowered 0.8680, difference +0.0241 (run-cluster bootstrap 95% CI -0.1241 to +0.1650; exact p=0.690).

The proxy follows Ellis et al.'s gamma=0.999, read-weight=0.1, and write-weight=0.5, but uses a frozen dependency-free lexical token counter. Historical direct-code responses did not retain the full inserted completion in Selenium action history, so this value is not an exact reproduction of DPR.

Acceptance rate is not reported because this interface did not record an explicit accept/reject action. A helper request is not treated as acceptance.

## Interpretation limits

These are exploratory pilot results. The exact test treats the randomized AB/BA run assignment as the experimental unit and enumerates all balanced assignments. With only 10 runs, p-values are coarse and statistical power is low. Problem rows are repeated simulations from the same model, not 60 independent human participants. Do not interpret a non-significant result as equivalence.

The condition is assigned by five-problem block, so task difficulty and period/order effects must be kept in the analysis. The problem-by-condition CSV is provided to diagnose those effects.
Performance preservation is not claimed: no noninferiority margin was preregistered, and a non-significant difference is not evidence of equivalence.
