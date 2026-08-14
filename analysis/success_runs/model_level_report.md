# Empowerment study: model-level analysis

This report separates results by assistant model. The main `report.md` remains the pooled completed-run analysis.

## Assistant: `deepseek/deepseek-chat-v3.1`

Simulated programmer model(s) represented: `deepseek/deepseek-chat-v3.1, qwen/qwen3-32b`  
Completed runs: **20** (10 AB, 10 BA).

| Outcome | Normal | Empowered | Difference |
|---|---:|---:|---:|
| Pass@1 | 0.790 | 0.750 | -0.040 |
| Helper requests per problem | 0.520 | 0.600 | +0.080 |
| Steps per problem | 3.160 | 3.420 | +0.260 |
| Seconds per problem | 126.720 | 135.020 | +8.300 |
| Adapted DPR proxy | 0.751 | 0.704 | -0.046 |

### Assistant intervention choices

| Choice | Normal | Empowered |
|---|---:|---:|
| concept_suggestion | 24 (46.2% valid-only; 46.2% incl. failures) | 31 (51.7% valid-only; 51.7% incl. failures) |
| code_suggestion | 20 (38.5% valid-only; 38.5% incl. failures) | 19 (31.7% valid-only; 31.7% incl. failures) |
| direct_code | 8 (15.4% valid-only; 15.4% incl. failures) | 10 (16.7% valid-only; 16.7% incl. failures) |
| failed_helper_request | 0 (0.0% incl. failures) | 0 (0.0% incl. failures) |
| total_helper_requests | 52 (100.0%) | 60 (100.0%) |

### Model self-estimates

| Estimate | Normal mean (n) | Empowered mean (n) |
|---|---:|---:|
| Selection uncertainty (0-100) | 12.40 (52) | 11.92 (60) |
| Learning support (0-100) | 82.21 (52) | 79.17 (60) |

These are assistant self-estimates, not measured uncertainty or observed human learning outcomes.

`failed_helper_request` includes unmatched requests in completed problem records and explicit terminal helper failures recorded in failed runs. `valid-only` percentages use the three valid choices; `incl. failures` percentages use valid plus failed requests.

Confidence intervals and the remaining outcomes are in `model_level_effects.csv`.

## Assistant: `google/gemma-4-31b-it`

Simulated programmer model(s) represented: `deepseek/deepseek-chat-v3.1, qwen/qwen3-32b`  
Completed runs: **20** (10 AB, 10 BA).

| Outcome | Normal | Empowered | Difference |
|---|---:|---:|---:|
| Pass@1 | 0.780 | 0.710 | -0.070 |
| Helper requests per problem | 0.590 | 0.460 | -0.130 |
| Steps per problem | 3.170 | 2.870 | -0.300 |
| Seconds per problem | 132.500 | 160.220 | +27.720 |
| Adapted DPR proxy | 0.729 | 0.674 | -0.056 |

### Assistant intervention choices

| Choice | Normal | Empowered |
|---|---:|---:|
| concept_suggestion | 30 (50.8% valid-only; 50.8% incl. failures) | 28 (60.9% valid-only; 60.9% incl. failures) |
| code_suggestion | 16 (27.1% valid-only; 27.1% incl. failures) | 15 (32.6% valid-only; 32.6% incl. failures) |
| direct_code | 13 (22.0% valid-only; 22.0% incl. failures) | 3 (6.5% valid-only; 6.5% incl. failures) |
| failed_helper_request | 0 (0.0% incl. failures) | 0 (0.0% incl. failures) |
| total_helper_requests | 59 (100.0%) | 46 (100.0%) |

### Model self-estimates

| Estimate | Normal mean (n) | Empowered mean (n) |
|---|---:|---:|
| Selection uncertainty (0-100) | 3.75 (56) | 5.00 (46) |
| Learning support (0-100) | 85.18 (56) | 85.76 (46) |

These are assistant self-estimates, not measured uncertainty or observed human learning outcomes.

`failed_helper_request` includes unmatched requests in completed problem records and explicit terminal helper failures recorded in failed runs. `valid-only` percentages use the three valid choices; `incl. failures` percentages use valid plus failed requests.

Confidence intervals and the remaining outcomes are in `model_level_effects.csv`.

## Assistant: `mistralai/mistral-small-3.2-24b-instruct`

Simulated programmer model(s) represented: `deepseek/deepseek-chat-v3.1, qwen/qwen3-32b`  
Completed runs: **20** (10 AB, 10 BA).

| Outcome | Normal | Empowered | Difference |
|---|---:|---:|---:|
| Pass@1 | 0.700 | 0.770 | +0.070 |
| Helper requests per problem | 0.480 | 0.410 | -0.070 |
| Steps per problem | 2.890 | 2.660 | -0.230 |
| Seconds per problem | 137.890 | 125.050 | -12.840 |
| Adapted DPR proxy | 0.654 | 0.717 | +0.064 |

### Assistant intervention choices

| Choice | Normal | Empowered |
|---|---:|---:|
| concept_suggestion | 31 (64.6% valid-only; 64.6% incl. failures) | 32 (78.0% valid-only; 78.0% incl. failures) |
| code_suggestion | 16 (33.3% valid-only; 33.3% incl. failures) | 9 (22.0% valid-only; 22.0% incl. failures) |
| direct_code | 1 (2.1% valid-only; 2.1% incl. failures) | 0 (0.0% valid-only; 0.0% incl. failures) |
| failed_helper_request | 0 (0.0% incl. failures) | 0 (0.0% incl. failures) |
| total_helper_requests | 48 (100.0%) | 41 (100.0%) |

### Model self-estimates

| Estimate | Normal mean (n) | Empowered mean (n) |
|---|---:|---:|
| Selection uncertainty (0-100) | 12.92 (48) | 14.15 (41) |
| Learning support (0-100) | 79.69 (48) | 80.00 (41) |

These are assistant self-estimates, not measured uncertainty or observed human learning outcomes.

`failed_helper_request` includes unmatched requests in completed problem records and explicit terminal helper failures recorded in failed runs. `valid-only` percentages use the three valid choices; `incl. failures` percentages use valid plus failed requests.

Confidence intervals and the remaining outcomes are in `model_level_effects.csv`.

## Assistant: `qwen/qwen3-32b`

Simulated programmer model(s) represented: `deepseek/deepseek-chat-v3.1, qwen/qwen3-32b`  
Completed runs: **20** (10 AB, 10 BA).

| Outcome | Normal | Empowered | Difference |
|---|---:|---:|---:|
| Pass@1 | 0.730 | 0.790 | +0.060 |
| Helper requests per problem | 0.300 | 0.290 | -0.010 |
| Steps per problem | 2.190 | 2.160 | -0.030 |
| Seconds per problem | 79.690 | 112.660 | +32.970 |
| Adapted DPR proxy | 0.682 | 0.748 | +0.066 |

### Assistant intervention choices

| Choice | Normal | Empowered |
|---|---:|---:|
| concept_suggestion | 0 (0.0% valid-only; 0.0% incl. failures) | 0 (0.0% valid-only; 0.0% incl. failures) |
| code_suggestion | 13 (43.3% valid-only; 43.3% incl. failures) | 14 (48.3% valid-only; 48.3% incl. failures) |
| direct_code | 17 (56.7% valid-only; 56.7% incl. failures) | 15 (51.7% valid-only; 51.7% incl. failures) |
| failed_helper_request | 0 (0.0% incl. failures) | 0 (0.0% incl. failures) |
| total_helper_requests | 30 (100.0%) | 29 (100.0%) |

### Model self-estimates

| Estimate | Normal mean (n) | Empowered mean (n) |
|---|---:|---:|
| Selection uncertainty (0-100) | 7.14 (28) | 7.76 (29) |
| Learning support (0-100) | 92.14 (28) | 93.10 (29) |

These are assistant self-estimates, not measured uncertainty or observed human learning outcomes.

`failed_helper_request` includes unmatched requests in completed problem records and explicit terminal helper failures recorded in failed runs. `valid-only` percentages use the three valid choices; `incl. failures` percentages use valid plus failed requests.

Confidence intervals and the remaining outcomes are in `model_level_effects.csv`.

