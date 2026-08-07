# Empowerment study: completed-run analysis

Analyzed **42 completed runs** and **420 problem attempts**. There were 21 AB and 21 BA assignments.
A separate failed-run analysis contains **53 failed runs**. They are not mixed into these completed-run estimates.
See `analysis/failed_runs/report.md` for technical failures and explicit unfinished-as-failure accounting.

## Main descriptive results

| Outcome | Normal | Empowered | Empowered − normal |
|---|---:|---:|---:|
| Passed problems | 168/210 (80.0%) | 172/210 (81.9%) | +0.10 passed/run |
| Helper requests | 95 | 102 | +0.17/run |
| Steps | 637 | 668 | +0.74/run |
| Task time | 17768s | 14280s | -83.0s/run |

Success-rate Wilson 95% intervals: normal 74.1%–84.8%; empowered 76.1%–86.5%.
Run-cluster bootstrap 95% CI for the Pass@1 difference (empowered − normal): -8.6% to +12.9%.

## Assistant intervention choices

| Choice | Normal | Empowered |
|---|---:|---:|
| concept_suggestion | 18 (18.9% valid-only; 18.4% incl. failures) | 25 (24.5% valid-only; 22.7% incl. failures) |
| code_suggestion | 38 (40.0% valid-only; 38.8% incl. failures) | 31 (30.4% valid-only; 28.2% incl. failures) |
| direct_code | 39 (41.1% valid-only; 39.8% incl. failures) | 46 (45.1% valid-only; 41.8% incl. failures) |
| failed_helper_request | 3 (3.1% incl. failures) | 8 (7.3% incl. failures) |
| total_helper_requests | 98 (100.0%) | 110 (100.0%) |

`failed_helper_request` includes unmatched requests in completed problem records and explicit terminal helper failures recorded in failed runs. `valid-only` percentages use the three valid response choices as the denominator; `incl. failures` percentages use valid plus failed requests.

## Ellis-aligned assistance-efficiency metric

Adapted DPR proxy: normal 0.7560, empowered 0.7764, difference +0.0204 (run-cluster bootstrap 95% CI -0.0787 to +0.1243).

The proxy follows Ellis et al.'s gamma=0.999, read-weight=0.1, and write-weight=0.5, but uses a frozen dependency-free lexical token counter. Historical direct-code responses did not retain the full inserted completion in Selenium action history, so this value is not an exact reproduction of DPR.

Acceptance rate is not reported because this interface did not record an explicit accept/reject action. A helper request is not treated as acceptance.

## Interpretation limits

These are exploratory pilot results. Problem rows are repeated simulations from the same model, not independent human participants.

The condition is assigned by five-problem block, so task difficulty and period/order effects must be kept in the analysis. The problem-by-condition CSV is provided to diagnose those effects.
Performance preservation is not claimed: no noninferiority margin was preregistered, and a non-significant difference is not evidence of equivalence.
