# Empowerment study: model-level analysis

This report separates results by assistant model. The main `report.md` remains the pooled completed-run analysis.

## Assistant: `deepseek/deepseek-chat-v3.1`

Simulated programmer model(s) represented: `deepseek/deepseek-chat-v3.1, qwen/qwen3-32b`  
Completed runs: **14** (7 AB, 7 BA).

| Outcome | Normal | Empowered | Difference |
|---|---:|---:|---:|
| Pass@1 | 0.800 | 0.814 | +0.014 |
| Helper requests per problem | 0.529 | 0.543 | +0.014 |
| Steps per problem | 3.143 | 3.286 | +0.143 |
| Seconds per problem | 108.986 | 60.057 | -48.929 |
| Adapted DPR proxy | 0.752 | 0.768 | +0.016 |

### Assistant intervention choices

| Choice | Normal | Empowered |
|---|---:|---:|
| concept_suggestion | 16 (43.2% valid-only; 43.2% incl. failures) | 22 (57.9% valid-only; 57.9% incl. failures) |
| code_suggestion | 16 (43.2% valid-only; 43.2% incl. failures) | 13 (34.2% valid-only; 34.2% incl. failures) |
| direct_code | 5 (13.5% valid-only; 13.5% incl. failures) | 3 (7.9% valid-only; 7.9% incl. failures) |
| failed_helper_request | 0 (0.0% incl. failures) | 0 (0.0% incl. failures) |
| total_helper_requests | 37 (100.0%) | 38 (100.0%) |

`failed_helper_request` includes unmatched requests in completed problem records and explicit terminal helper failures recorded in failed runs. `valid-only` percentages use the three valid choices; `incl. failures` percentages use valid plus failed requests.

Confidence intervals and the remaining outcomes are in `model_level_effects.csv`.

## Assistant: `openai/gpt-oss-120b`

Simulated programmer model(s) represented: `deepseek/deepseek-chat-v3.1, qwen/qwen3-32b`  
Completed runs: **14** (7 AB, 7 BA).

| Outcome | Normal | Empowered | Difference |
|---|---:|---:|---:|
| Pass@1 | 0.786 | 0.800 | +0.014 |
| Helper requests per problem | 0.471 | 0.571 | +0.100 |
| Steps per problem | 3.243 | 3.471 | +0.229 |
| Seconds per problem | 73.429 | 79.386 | +5.957 |
| Adapted DPR proxy | 0.750 | 0.764 | +0.014 |

### Assistant intervention choices

| Choice | Normal | Empowered |
|---|---:|---:|
| concept_suggestion | 2 (6.1% valid-only; 5.9% incl. failures) | 2 (5.0% valid-only; 5.0% incl. failures) |
| code_suggestion | 13 (39.4% valid-only; 38.2% incl. failures) | 12 (30.0% valid-only; 30.0% incl. failures) |
| direct_code | 18 (54.5% valid-only; 52.9% incl. failures) | 26 (65.0% valid-only; 65.0% incl. failures) |
| failed_helper_request | 1 (2.9% incl. failures) | 0 (0.0% incl. failures) |
| total_helper_requests | 34 (100.0%) | 40 (100.0%) |

`failed_helper_request` includes unmatched requests in completed problem records and explicit terminal helper failures recorded in failed runs. `valid-only` percentages use the three valid choices; `incl. failures` percentages use valid plus failed requests.

Confidence intervals and the remaining outcomes are in `model_level_effects.csv`.

## Assistant: `qwen/qwen3-32b`

Simulated programmer model(s) represented: `deepseek/deepseek-chat-v3.1, qwen/qwen3-32b`  
Completed runs: **14** (7 AB, 7 BA).

| Outcome | Normal | Empowered | Difference |
|---|---:|---:|---:|
| Pass@1 | 0.814 | 0.843 | +0.029 |
| Helper requests per problem | 0.357 | 0.343 | -0.014 |
| Steps per problem | 2.714 | 2.786 | +0.071 |
| Seconds per problem | 71.414 | 64.557 | -6.857 |
| Adapted DPR proxy | 0.766 | 0.797 | +0.031 |

### Assistant intervention choices

| Choice | Normal | Empowered |
|---|---:|---:|
| concept_suggestion | 0 (0.0% valid-only; 0.0% incl. failures) | 1 (4.2% valid-only; 3.1% incl. failures) |
| code_suggestion | 9 (36.0% valid-only; 33.3% incl. failures) | 6 (25.0% valid-only; 18.8% incl. failures) |
| direct_code | 16 (64.0% valid-only; 59.3% incl. failures) | 17 (70.8% valid-only; 53.1% incl. failures) |
| failed_helper_request | 2 (7.4% incl. failures) | 8 (25.0% incl. failures) |
| total_helper_requests | 27 (100.0%) | 32 (100.0%) |

`failed_helper_request` includes unmatched requests in completed problem records and explicit terminal helper failures recorded in failed runs. `valid-only` percentages use the three valid choices; `incl. failures` percentages use valid plus failed requests.

Confidence intervals and the remaining outcomes are in `model_level_effects.csv`.

