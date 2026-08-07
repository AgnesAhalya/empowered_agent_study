# Empowerment study: failed-run analysis

Failed runs recorded: **53**.
Genuine technical failures excluded from performance calculations: **10**.
Unfinished tasks counted as Pass@1 failures in nontechnical failed runs: **37**.

## Nontechnical failed-run Pass@1 accounting

| Condition | Outcomes | Passed | Failed | Pass@1 | Unfinished failures |
|---|---:|---:|---:|---:|---:|
| normal_selector | 140 | 97 | 43 | 69.3% | 21 |
| empowered_selector | 140 | 94 | 46 | 67.1% | 16 |

Technical crashes are listed in `failed_runs.csv`. Their partial task records are retained in `failure_problem_level.csv` for audit, but are not converted into model-performance outcomes.
