# Empowerment study: completed-run analysis

Analyzed **30 completed runs** and **900 problem attempts**. There were 15 AB and 15 BA assignments.
A separate failed-run analysis contains **2 failed runs**. They are not mixed into these completed-run estimates.
See `analysis/failed_runs/report.md` for technical failures and explicit unfinished-as-failure accounting.

## Main descriptive results

| Outcome | Normal | Empowered | Empowered − normal |
|---|---:|---:|---:|
| Passed problems | 331/450 (73.6%) | 330/450 (73.3%) | -0.03 passed/run |
| Helper requests | 414 | 437 | +0.77/run |
| Steps | 1945 | 1985 | +1.33/run |
| Task time | 26888s | 28716s | +60.9s/run |

Success-rate Wilson 95% intervals: normal 69.3%–77.4%; empowered 69.1%–77.2%.
Run-cluster bootstrap 95% CI for the Pass@1 difference (empowered − normal): -6.4% to +6.0%.

## Assistant intervention choices

| Choice | Normal | Empowered |
|---|---:|---:|
| concept_suggestion | 300 (72.5% valid-only; 72.1% incl. failures) | 337 (77.1% valid-only; 77.1% incl. failures) |
| code_suggestion | 74 (17.9% valid-only; 17.8% incl. failures) | 89 (20.4% valid-only; 20.4% incl. failures) |
| direct_code | 40 (9.7% valid-only; 9.6% incl. failures) | 11 (2.5% valid-only; 2.5% incl. failures) |
| failed_helper_request | 2 (0.5% incl. failures) | 0 (0.0% incl. failures) |
| total_helper_requests | 416 (100.0%) | 437 (100.0%) |

## Model self-estimates

| Estimate | Normal mean (n) | Empowered mean (n) |
|---|---:|---:|
| Selection uncertainty (0-100) | 9.65 (409) | 10.17 (435) |
| Learning support (0-100) | 81.23 (409) | 82.06 (435) |

These are assistant self-estimates, not measured uncertainty or observed human learning outcomes.

`failed_helper_request` includes unmatched requests in completed problem records and explicit terminal helper failures recorded in failed runs. `valid-only` percentages use the three valid response choices as the denominator; `incl. failures` percentages use valid plus failed requests.

## Ellis-aligned assistance-efficiency metric

Adapted DPR proxy: normal 0.6468, empowered 0.6341, difference -0.0127 (run-cluster bootstrap 95% CI -0.0748 to +0.0482).

The proxy follows Ellis et al.'s gamma=0.999, read-weight=0.1, and write-weight=0.5, but uses a frozen dependency-free lexical token counter. Historical direct-code responses did not retain the full inserted completion in Selenium action history, so this value is not an exact reproduction of DPR.

Acceptance rate is not reported because this interface did not record an explicit accept/reject action. A helper request is not treated as acceptance.

## Interpretation limits

These are exploratory pilot results. Problem rows are repeated simulations from the same model, not independent human participants.

The condition is assigned by five-problem block, so task difficulty and period/order effects must be kept in the analysis. The problem-by-condition CSV is provided to diagnose those effects.
Performance preservation is not claimed: no noninferiority margin was preregistered, and a non-significant difference is not evidence of equivalence.
