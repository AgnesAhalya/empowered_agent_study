# Empowerment study: model-level analysis

This report separates results by assistant model. The main `report.md` remains the pooled completed-run analysis.

## Assistant: `deepseek/deepseek-chat-v3.1`

Simulated programmer model(s) represented: `deepseek/deepseek-chat-v3.1, qwen/qwen3-32b`  
Completed runs: **30** (15 AB, 15 BA).

| Outcome | Normal | Empowered | Difference |
|---|---:|---:|---:|
| Pass@1 | 0.740 | 0.740 | +0.000 |
| Helper requests per problem | 0.700 | 0.880 | +0.180 |
| Steps per problem | 3.712 | 4.228 | +0.516 |
| Seconds per problem | 86.948 | 93.420 | +6.472 |
| Adapted DPR proxy | 0.668 | 0.655 | -0.013 |

### Assistant intervention choices

| Choice | Normal | Empowered |
|---|---:|---:|
| concept_suggestion | 112 (64.0% valid-only; 64.0% incl. failures) | 137 (62.3% valid-only; 62.3% incl. failures) |
| code_suggestion | 47 (26.9% valid-only; 26.9% incl. failures) | 62 (28.2% valid-only; 28.2% incl. failures) |
| direct_code | 16 (9.1% valid-only; 9.1% incl. failures) | 21 (9.5% valid-only; 9.5% incl. failures) |
| failed_helper_request | 0 (0.0% incl. failures) | 0 (0.0% incl. failures) |
| total_helper_requests | 175 (100.0%) | 220 (100.0%) |

### Model self-estimates

| Estimate | Normal mean (n) | Empowered mean (n) |
|---|---:|---:|
| Selection uncertainty (0-100) | 13.05 (174) | 12.55 (220) |
| Learning support (0-100) | 82.07 (174) | 80.98 (220) |

These are assistant self-estimates, not measured uncertainty or observed human learning outcomes.

`failed_helper_request` includes unmatched requests in completed problem records and explicit terminal helper failures recorded in failed runs. `valid-only` percentages use the three valid choices; `incl. failures` percentages use valid plus failed requests.

Confidence intervals and the remaining outcomes are in `model_level_effects.csv`.

## Assistant: `google/gemma-4-31b-it`

Simulated programmer model(s) represented: `deepseek/deepseek-chat-v3.1, qwen/qwen3-32b`  
Completed runs: **30** (15 AB, 15 BA).

| Outcome | Normal | Empowered | Difference |
|---|---:|---:|---:|
| Pass@1 | 0.752 | 0.716 | -0.036 |
| Helper requests per problem | 0.800 | 0.728 | -0.072 |
| Steps per problem | 3.816 | 3.828 | +0.012 |
| Seconds per problem | 88.088 | 103.288 | +15.200 |
| Adapted DPR proxy | 0.684 | 0.647 | -0.037 |

### Assistant intervention choices

| Choice | Normal | Empowered |
|---|---:|---:|
| concept_suggestion | 131 (65.5% valid-only; 65.5% incl. failures) | 141 (77.5% valid-only; 77.5% incl. failures) |
| code_suggestion | 28 (14.0% valid-only; 14.0% incl. failures) | 38 (20.9% valid-only; 20.9% incl. failures) |
| direct_code | 41 (20.5% valid-only; 20.5% incl. failures) | 3 (1.6% valid-only; 1.6% incl. failures) |
| failed_helper_request | 0 (0.0% incl. failures) | 0 (0.0% incl. failures) |
| total_helper_requests | 200 (100.0%) | 182 (100.0%) |

### Model self-estimates

| Estimate | Normal mean (n) | Empowered mean (n) |
|---|---:|---:|
| Selection uncertainty (0-100) | 2.85 (193) | 3.50 (180) |
| Learning support (0-100) | 83.01 (193) | 85.47 (180) |

These are assistant self-estimates, not measured uncertainty or observed human learning outcomes.

`failed_helper_request` includes unmatched requests in completed problem records and explicit terminal helper failures recorded in failed runs. `valid-only` percentages use the three valid choices; `incl. failures` percentages use valid plus failed requests.

Confidence intervals and the remaining outcomes are in `model_level_effects.csv`.

## Assistant: `mistralai/mistral-small-3.2-24b-instruct`

Simulated programmer model(s) represented: `deepseek/deepseek-chat-v3.1, qwen/qwen3-32b`  
Completed runs: **30** (15 AB, 15 BA).

| Outcome | Normal | Empowered | Difference |
|---|---:|---:|---:|
| Pass@1 | 0.740 | 0.756 | +0.016 |
| Helper requests per problem | 0.792 | 0.728 | -0.064 |
| Steps per problem | 3.940 | 3.464 | -0.476 |
| Seconds per problem | 91.360 | 86.272 | -5.088 |
| Adapted DPR proxy | 0.666 | 0.677 | +0.011 |

### Assistant intervention choices

| Choice | Normal | Empowered |
|---|---:|---:|
| concept_suggestion | 142 (71.7% valid-only; 71.7% incl. failures) | 150 (82.4% valid-only; 82.4% incl. failures) |
| code_suggestion | 51 (25.8% valid-only; 25.8% incl. failures) | 32 (17.6% valid-only; 17.6% incl. failures) |
| direct_code | 5 (2.5% valid-only; 2.5% incl. failures) | 0 (0.0% valid-only; 0.0% incl. failures) |
| failed_helper_request | 0 (0.0% incl. failures) | 0 (0.0% incl. failures) |
| total_helper_requests | 198 (100.0%) | 182 (100.0%) |

### Model self-estimates

| Estimate | Normal mean (n) | Empowered mean (n) |
|---|---:|---:|
| Selection uncertainty (0-100) | 13.13 (198) | 14.07 (182) |
| Learning support (0-100) | 79.77 (198) | 79.51 (182) |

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

