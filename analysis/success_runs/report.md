# Empowerment study: completed-run analysis

Analyzed **9 completed runs** and **90 problem attempts**. There were 4 AB and 5 BA assignments.
A separate failed-run analysis contains **7 failed runs**. They are not mixed into these completed-run estimates.
See `analysis/failed_runs/report.md` for technical failures and explicit unfinished-as-failure accounting.

## Main descriptive results

| Outcome | Normal | Empowered | Empowered − normal | Exact p |
|---|---:|---:|---:|---:|
| Passed problems | 43/45 (95.6%) | 43/45 (95.6%) | +0.00 passed/run | 1.000 |
| Helper requests | 68 | 48 | -2.22/run | 0.151 |
| Steps | 311 | 274 | -4.11/run | 0.571 |
| Task time | 5540s | 3848s | -188.0s/run | 0.071 |

Success-rate Wilson 95% intervals: normal 85.2%–98.8%; empowered 85.2%–98.8%.
Run-cluster bootstrap 95% CI for the Pass@1 difference (empowered − normal): -8.9% to +8.9%.

## Assistant intervention choices

| Choice | Normal | Empowered | Share difference (95% CI) | Exact p |
|---|---:|---:|---:|---:|
| concept_suggestion | 10 (14.7%) | 11 (22.9%) | +8.2% (-10.5% to +25.2%) | 0.413 |
| code_suggestion | 16 (23.5%) | 18 (37.5%) | +14.0% (-5.5% to +34.2%) | 0.286 |
| direct_code | 42 (61.8%) | 19 (39.6%) | -22.2% (-39.9% to -0.6%) | 0.063 |

## Ellis-aligned assistance-efficiency metric

Adapted DPR proxy: normal 0.8709, empowered 0.8991, difference +0.0283 (run-cluster bootstrap 95% CI -0.0819 to +0.1350; exact p=0.452).

The proxy follows Ellis et al.'s gamma=0.999, read-weight=0.1, and write-weight=0.5, but uses a frozen dependency-free lexical token counter. Historical direct-code responses did not retain the full inserted completion in Selenium action history, so this value is not an exact reproduction of DPR.

Acceptance rate is not reported because this interface did not record an explicit accept/reject action. A helper request is not treated as acceptance.

## Interpretation limits

These are exploratory pilot results. The exact test treats the randomized AB/BA run assignment as the experimental unit and enumerates all balanced assignments. With only 9 runs, p-values are coarse and statistical power is low. Problem rows are repeated simulations from the same model, not 60 independent human participants. Do not interpret a non-significant result as equivalence.

The condition is assigned by five-problem block, so task difficulty and period/order effects must be kept in the analysis. The problem-by-condition CSV is provided to diagnose those effects.
Performance preservation is not claimed: no noninferiority margin was preregistered, and a non-significant difference is not evidence of equivalence.
