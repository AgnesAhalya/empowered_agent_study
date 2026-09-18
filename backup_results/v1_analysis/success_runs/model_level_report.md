# Empowerment study: model-level analysis

This report separates results by assistant model. The main `report.md` remains the pooled completed-run analysis.

## Assistant: `deepseek/deepseek-chat-v3.1`

Simulated programmer model(s) represented: `deepseek/deepseek-chat-v3.1`  
Completed runs: **10** (5 AB, 5 BA).

| Outcome | Normal | Empowered | Difference |
|---|---:|---:|---:|
| Pass@1 | 0.707 | 0.733 | +0.027 |
| Helper requests per problem | 0.820 | 1.067 | +0.247 |
| Steps per problem | 4.080 | 4.767 | +0.687 |
| Seconds per problem | 60.433 | 65.687 | +5.253 |
| Adapted DPR proxy | 0.613 | 0.623 | +0.010 |

### Assistant intervention choices

| Choice | Normal | Empowered |
|---|---:|---:|
| concept_suggestion | 88 (71.5% valid-only; 71.5% incl. failures) | 106 (66.2% valid-only; 66.2% incl. failures) |
| code_suggestion | 27 (22.0% valid-only; 22.0% incl. failures) | 43 (26.9% valid-only; 26.9% incl. failures) |
| direct_code | 8 (6.5% valid-only; 6.5% incl. failures) | 11 (6.9% valid-only; 6.9% incl. failures) |
| failed_helper_request | 0 (0.0% incl. failures) | 0 (0.0% incl. failures) |
| total_helper_requests | 123 (100.0%) | 160 (100.0%) |

### Model self-estimates

| Estimate | Normal mean (n) | Empowered mean (n) |
|---|---:|---:|
| Selection uncertainty (0-100) | 13.32 (122) | 12.78 (160) |
| Learning support (0-100) | 82.01 (122) | 81.66 (160) |

These are assistant self-estimates, not measured uncertainty or observed human learning outcomes.

`failed_helper_request` includes unmatched requests in completed problem records and explicit terminal helper failures recorded in failed runs. `valid-only` percentages use the three valid choices; `incl. failures` percentages use valid plus failed requests.

Confidence intervals and the remaining outcomes are in `model_level_effects.csv`.

## Assistant: `google/gemma-4-31b-it`

Simulated programmer model(s) represented: `deepseek/deepseek-chat-v3.1`  
Completed runs: **10** (5 AB, 5 BA).

| Outcome | Normal | Empowered | Difference |
|---|---:|---:|---:|
| Pass@1 | 0.733 | 0.720 | -0.013 |
| Helper requests per problem | 0.940 | 0.907 | -0.033 |
| Steps per problem | 4.247 | 4.467 | +0.220 |
| Seconds per problem | 58.480 | 65.333 | +6.853 |
| Adapted DPR proxy | 0.653 | 0.629 | -0.024 |

### Assistant intervention choices

| Choice | Normal | Empowered |
|---|---:|---:|
| concept_suggestion | 101 (71.6% valid-only; 71.6% incl. failures) | 113 (83.1% valid-only; 83.1% incl. failures) |
| code_suggestion | 12 (8.5% valid-only; 8.5% incl. failures) | 23 (16.9% valid-only; 16.9% incl. failures) |
| direct_code | 28 (19.9% valid-only; 19.9% incl. failures) | 0 (0.0% valid-only; 0.0% incl. failures) |
| failed_helper_request | 0 (0.0% incl. failures) | 0 (0.0% incl. failures) |
| total_helper_requests | 141 (100.0%) | 136 (100.0%) |

### Model self-estimates

| Estimate | Normal mean (n) | Empowered mean (n) |
|---|---:|---:|
| Selection uncertainty (0-100) | 2.48 (137) | 2.99 (134) |
| Learning support (0-100) | 82.12 (137) | 85.37 (134) |

These are assistant self-estimates, not measured uncertainty or observed human learning outcomes.

`failed_helper_request` includes unmatched requests in completed problem records and explicit terminal helper failures recorded in failed runs. `valid-only` percentages use the three valid choices; `incl. failures` percentages use valid plus failed requests.

Confidence intervals and the remaining outcomes are in `model_level_effects.csv`.

## Assistant: `mistralai/mistral-small-3.2-24b-instruct`

Simulated programmer model(s) represented: `deepseek/deepseek-chat-v3.1`  
Completed runs: **10** (5 AB, 5 BA).

| Outcome | Normal | Empowered | Difference |
|---|---:|---:|---:|
| Pass@1 | 0.767 | 0.747 | -0.020 |
| Helper requests per problem | 1.000 | 0.940 | -0.060 |
| Steps per problem | 4.640 | 4.000 | -0.640 |
| Seconds per problem | 60.340 | 60.420 | +0.080 |
| Adapted DPR proxy | 0.674 | 0.650 | -0.024 |

### Assistant intervention choices

| Choice | Normal | Empowered |
|---|---:|---:|
| concept_suggestion | 111 (74.0% valid-only; 73.0% incl. failures) | 118 (83.7% valid-only; 83.7% incl. failures) |
| code_suggestion | 35 (23.3% valid-only; 23.0% incl. failures) | 23 (16.3% valid-only; 16.3% incl. failures) |
| direct_code | 4 (2.7% valid-only; 2.6% incl. failures) | 0 (0.0% valid-only; 0.0% incl. failures) |
| failed_helper_request | 2 (1.3% incl. failures) | 0 (0.0% incl. failures) |
| total_helper_requests | 152 (100.0%) | 141 (100.0%) |

### Model self-estimates

| Estimate | Normal mean (n) | Empowered mean (n) |
|---|---:|---:|
| Selection uncertainty (0-100) | 13.20 (150) | 14.04 (141) |
| Learning support (0-100) | 79.80 (150) | 79.36 (141) |

These are assistant self-estimates, not measured uncertainty or observed human learning outcomes.

`failed_helper_request` includes unmatched requests in completed problem records and explicit terminal helper failures recorded in failed runs. `valid-only` percentages use the three valid choices; `incl. failures` percentages use valid plus failed requests.

Confidence intervals and the remaining outcomes are in `model_level_effects.csv`.

