# Empowerment study: completed-run analysis

Analyzed **80 completed runs** and **800 problem attempts**. There were 40 AB and 40 BA assignments.
A separate failed-run analysis contains **0 failed runs**. They are not mixed into these completed-run estimates.
See `analysis/failed_runs/report.md` for technical failures and explicit unfinished-as-failure accounting.

## Main descriptive results

| Outcome | Normal | Empowered | Empowered − normal |
|---|---:|---:|---:|
| Passed problems | 300/400 (75.0%) | 302/400 (75.5%) | +0.03 passed/run |
| Helper requests | 189 | 176 | -0.16/run |
| Steps | 1141 | 1111 | -0.38/run |
| Task time | 47680s | 53295s | +70.2s/run |

Success-rate Wilson 95% intervals: normal 70.5%–79.0%; empowered 71.1%–79.5%.
Run-cluster bootstrap 95% CI for the Pass@1 difference (empowered − normal): -7.5% to +8.5%.

## Assistant intervention choices

| Choice | Normal | Empowered |
|---|---:|---:|
| concept_suggestion | 85 (45.0% valid-only; 45.0% incl. failures) | 91 (51.7% valid-only; 51.7% incl. failures) |
| code_suggestion | 65 (34.4% valid-only; 34.4% incl. failures) | 57 (32.4% valid-only; 32.4% incl. failures) |
| direct_code | 39 (20.6% valid-only; 20.6% incl. failures) | 28 (15.9% valid-only; 15.9% incl. failures) |
| failed_helper_request | 0 (0.0% incl. failures) | 0 (0.0% incl. failures) |
| total_helper_requests | 189 (100.0%) | 176 (100.0%) |

## Model self-estimates

| Estimate | Normal mean (n) | Empowered mean (n) |
|---|---:|---:|
| Selection uncertainty (0-100) | 9.10 (184) | 9.94 (176) |
| Learning support (0-100) | 83.97 (184) | 83.38 (176) |

These are assistant self-estimates, not measured uncertainty or observed human learning outcomes.

`failed_helper_request` includes unmatched requests in completed problem records and explicit terminal helper failures recorded in failed runs. `valid-only` percentages use the three valid response choices as the denominator; `incl. failures` percentages use valid plus failed requests.

## Ellis-aligned assistance-efficiency metric

Adapted DPR proxy: normal 0.7040, empowered 0.7110, difference +0.0070 (run-cluster bootstrap 95% CI -0.0723 to +0.0840).

The proxy follows Ellis et al.'s gamma=0.999, read-weight=0.1, and write-weight=0.5, but uses a frozen dependency-free lexical token counter. Historical direct-code responses did not retain the full inserted completion in Selenium action history, so this value is not an exact reproduction of DPR.

Acceptance rate is not reported because this interface did not record an explicit accept/reject action. A helper request is not treated as acceptance.

## Interpretation limits

These are exploratory pilot results. Problem rows are repeated simulations from the same model, not independent human participants.

The condition is assigned by five-problem block, so task difficulty and period/order effects must be kept in the analysis. The problem-by-condition CSV is provided to diagnose those effects.
Performance preservation is not claimed: no noninferiority margin was preregistered, and a non-significant difference is not evidence of equivalence.
