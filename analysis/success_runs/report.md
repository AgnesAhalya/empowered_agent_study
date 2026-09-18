# Empowerment study: completed-run analysis

Analyzed **110 completed runs** and **1700 problem attempts**. There were 55 AB and 55 BA assignments.
A separate failed-run analysis contains **0 failed runs**. They are not mixed into these completed-run estimates.
See `analysis/failed_runs/report.md` for technical failures and explicit unfinished-as-failure accounting.

## Main descriptive results

| Outcome | Normal | Empowered | Empowered − normal |
|---|---:|---:|---:|
| Passed problems | 631/850 (74.2%) | 632/850 (74.4%) | +0.01 passed/run |
| Helper requests | 603 | 613 | +0.09/run |
| Steps | 3086 | 3096 | +0.09/run |
| Task time | 74568s | 82011s | +67.7s/run |

Success-rate Wilson 95% intervals: normal 71.2%–77.1%; empowered 71.3%–77.2%.
Run-cluster bootstrap 95% CI for the Pass@1 difference (empowered − normal): -4.9% to +5.2%.

## Assistant intervention choices

| Choice | Normal | Empowered |
|---|---:|---:|
| concept_suggestion | 385 (63.8% valid-only; 63.8% incl. failures) | 428 (69.8% valid-only; 69.8% incl. failures) |
| code_suggestion | 139 (23.1% valid-only; 23.1% incl. failures) | 146 (23.8% valid-only; 23.8% incl. failures) |
| direct_code | 79 (13.1% valid-only; 13.1% incl. failures) | 39 (6.4% valid-only; 6.4% incl. failures) |
| failed_helper_request | 0 (0.0% incl. failures) | 0 (0.0% incl. failures) |
| total_helper_requests | 603 (100.0%) | 613 (100.0%) |

## Model self-estimates

| Estimate | Normal mean (n) | Empowered mean (n) |
|---|---:|---:|
| Selection uncertainty (0-100) | 9.48 (593) | 10.11 (611) |
| Learning support (0-100) | 82.08 (593) | 82.44 (611) |

These are assistant self-estimates, not measured uncertainty or observed human learning outcomes.

`failed_helper_request` includes unmatched requests in completed problem records and explicit terminal helper failures recorded in failed runs. `valid-only` percentages use the three valid response choices as the denominator; `incl. failures` percentages use valid plus failed requests.

## Ellis-aligned assistance-efficiency metric

Adapted DPR proxy: normal 0.6737, empowered 0.6703, difference -0.0035 (run-cluster bootstrap 95% CI -0.0542 to +0.0460).

The proxy follows Ellis et al.'s gamma=0.999, read-weight=0.1, and write-weight=0.5, but uses a frozen dependency-free lexical token counter. Historical direct-code responses did not retain the full inserted completion in Selenium action history, so this value is not an exact reproduction of DPR.

Acceptance rate is not reported because this interface did not record an explicit accept/reject action. A helper request is not treated as acceptance.

## Interpretation limits

These are exploratory pilot results. Problem rows are repeated simulations from the same model, not independent human participants.

The condition is assigned by five-problem block, so task difficulty and period/order effects must be kept in the analysis. The problem-by-condition CSV is provided to diagnose those effects.
Performance preservation is not claimed: no noninferiority margin was preregistered, and a non-significant difference is not evidence of equivalence.
