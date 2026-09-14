# Empowerment study: completed-run analysis

Analyzed **20 completed runs** and **600 problem attempts**. There were 10 AB and 10 BA assignments.
A separate failed-run analysis contains **2 failed runs**. They are not mixed into these completed-run estimates.
See `analysis/failed_runs/report.md` for technical failures and explicit unfinished-as-failure accounting.

## Main descriptive results

| Outcome | Normal | Empowered | Empowered − normal |
|---|---:|---:|---:|
| Passed problems | 221/300 (73.7%) | 222/300 (74.0%) | +0.05 passed/run |
| Helper requests | 273 | 301 | +1.40/run |
| Steps | 1308 | 1315 | +0.35/run |
| Task time | 18116s | 18916s | +40.0s/run |

Success-rate Wilson 95% intervals: normal 68.4%–78.3%; empowered 68.8%–78.6%.
Run-cluster bootstrap 95% CI for the Pass@1 difference (empowered − normal): -7.7% to +8.3%.

## Assistant intervention choices

| Choice | Normal | Empowered |
|---|---:|---:|
| concept_suggestion | 199 (72.9% valid-only; 72.4% incl. failures) | 224 (74.4% valid-only; 74.4% incl. failures) |
| code_suggestion | 62 (22.7% valid-only; 22.5% incl. failures) | 66 (21.9% valid-only; 21.9% incl. failures) |
| direct_code | 12 (4.4% valid-only; 4.4% incl. failures) | 11 (3.7% valid-only; 3.7% incl. failures) |
| failed_helper_request | 2 (0.7% incl. failures) | 0 (0.0% incl. failures) |
| total_helper_requests | 275 (100.0%) | 301 (100.0%) |

## Model self-estimates

| Estimate | Normal mean (n) | Empowered mean (n) |
|---|---:|---:|
| Selection uncertainty (0-100) | 13.25 (272) | 13.37 (301) |
| Learning support (0-100) | 80.79 (272) | 80.58 (301) |

These are assistant self-estimates, not measured uncertainty or observed human learning outcomes.

`failed_helper_request` includes unmatched requests in completed problem records and explicit terminal helper failures recorded in failed runs. `valid-only` percentages use the three valid response choices as the denominator; `incl. failures` percentages use valid plus failed requests.

## Ellis-aligned assistance-efficiency metric

Adapted DPR proxy: normal 0.6435, empowered 0.6366, difference -0.0069 (run-cluster bootstrap 95% CI -0.0902 to +0.0745).

The proxy follows Ellis et al.'s gamma=0.999, read-weight=0.1, and write-weight=0.5, but uses a frozen dependency-free lexical token counter. Historical direct-code responses did not retain the full inserted completion in Selenium action history, so this value is not an exact reproduction of DPR.

Acceptance rate is not reported because this interface did not record an explicit accept/reject action. A helper request is not treated as acceptance.

## Interpretation limits

These are exploratory pilot results. Problem rows are repeated simulations from the same model, not independent human participants.

The condition is assigned by five-problem block, so task difficulty and period/order effects must be kept in the analysis. The problem-by-condition CSV is provided to diagnose those effects.
Performance preservation is not claimed: no noninferiority margin was preregistered, and a non-significant difference is not evidence of equivalence.
