# Empowerment study: failed-run analysis

Failed runs recorded: **7**.
Genuine technical failures excluded from performance calculations: **4**.
Unfinished tasks counted as Pass@1 failures in nontechnical failed runs: **5**.

## Nontechnical failed-run Pass@1 accounting

| Condition | Outcomes | Passed | Failed | Pass@1 | Unfinished failures |
|---|---:|---:|---:|---:|---:|
| normal_selector | 15 | 15 | 0 | 100.0% | 0 |
| empowered_selector | 15 | 6 | 9 | 40.0% | 5 |

Technical crashes are listed in `failed_runs.csv`. Their partial task records are retained in `failure_problem_level.csv` for audit, but are not converted into model-performance outcomes.
