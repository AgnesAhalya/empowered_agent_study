# Analysis guide

Start with the Markdown reports. The CSV files are the detailed tables used for
checking results or making plots; the JSON files are machine-readable summaries.

## Which report should I read?

- `success_runs/report.md`: the main analysis. It pools all fully completed,
  balanced runs and compares the normal and empowered conditions.
- `success_runs/model_level_report.md`: the same comparison separated by
  assistant model. Use this to see whether the condition effect differs between
  assistant models.
- `failed_runs/report.md`: explains runs that did not finish. Technical failures
  are kept separate; unfinished nontechnical attempts are explicitly counted as
  Pass@1 failures.

The model-level report may currently match the pooled report when the dataset has
only one assistant model. It will become different automatically when completed
runs from additional assistant models are added.

## `success_runs/` files

| File | What it does |
|---|---|
| `report.md` | Human-readable pooled results for completed runs. |
| `model_level_report.md` | Human-readable results for each assistant model. |
| `summary.json` | Machine-readable overview of the pooled analysis and links to the model-level outputs. |
| `problem_level.csv` | One row per completed problem attempt; the most detailed analysis table. |
| `run_condition_summary.csv` | One row per run and condition; useful because randomization happened at run/block level. |
| `condition_summary.csv` | Overall descriptive totals and averages for normal versus empowered. |
| `model_level_condition_summary.csv` | Descriptive condition results within each assistant model. |
| `model_level_effects.csv` | Assistant-model descriptive effect sizes and run-cluster bootstrap intervals. |
| `ellis_aligned_effects.csv` | Pooled Ellis-aligned outcomes, effect sizes, and bootstrap confidence intervals. |
| `grouped_results.csv` | Lightweight descriptive breakdowns by model, task difficulty, and task source; no model-level inference. |
| `problem_condition_summary.csv` | Results for each problem under each condition; helps detect task-difficulty imbalance. |

## `failed_runs/` files

| File | What it does |
|---|---|
| `report.md` | Human-readable failure summary. |
| `summary.json` | Machine-readable failure counts and classifications. |
| `failed_runs.csv` | One row per failed run, including the failure classification and error. |
| `failure_problem_level.csv` | Observed partial attempts plus any explicitly imputed unfinished failures. |
| `failure_condition_summary.csv` | Pass@1 accounting by condition for nontechnical failed runs. |

## Important distinctions

- **Pooled analysis** asks: “Across all completed runs, what changed between
  normal and empowered?”
- **Model-level analysis** asks: “For this particular assistant model, what
  changed between normal and empowered?”
- **Failed-run analysis** asks: “Why did runs stop, and which unfinished tasks
  should count as performance failures?”
- **Descriptive summaries** show observed averages and counts.
- **Run-cluster bootstrap intervals** show uncertainty while keeping attempts
  from the same run together.

## Regenerating everything

From the repository root:

```bash
python3 app/scripts/analyze_success_runs.py
```

This refreshes both `success_runs/` and `failed_runs/`. Existing pooled outputs
are retained, and the model-level files are generated in addition to them.


### The two conditions

- **Normal / `normal_selector`**: the normal version of the assistant.
- **Empowered / `empowered_selector`**: the version being tested with the
  empowerment intervention.
- **Empowered − normal / difference**: the empowered value minus the normal
  value. A positive number means empowered produced more; a negative number
  means empowered produced less. Whether positive is good depends on the
  outcome. For Pass@1 and DPR, higher is normally better. For time, steps, and
  helper requests, lower may mean greater efficiency.

### Performance values

- **Passed**: the number of problem attempts that passed the tests.
- **Failed**: the number of attempts that did not pass.
- **Pass@1**: the percentage of problem attempts solved successfully in the
  recorded attempt. For example, `0.92` means 92 out of every 100 attempts were
  successful. Higher is better.
- **Success rate**: another name for Pass@1 in these files.
- **Problem attempts / problem rollouts / observations**: how many problem
  records were included in that calculation. These are repeated simulated
  attempts, not human participants.
- **Unfinished imputed failure**: a task that was never completed because a
  nontechnical run stopped. It is added as a failed attempt instead of being
  silently removed.

### Effort and efficiency values

- **Helper requests**: how many times the simulated programmer asked the
  assistant for help. Fewer requests can indicate greater efficiency, but it
  could also mean that the programmer did not seek useful help.
- **Steps used**: how many recorded actions were needed to work on the problem.
  Fewer steps usually means a shorter workflow.
- **Test runs**: how many times the submitted code was tested while solving the
  problem.
- **Duration seconds / task time**: elapsed time spent on a problem. Lower is
  faster.
- **Response characters**: assistant response length measured in characters.
  This is a simple length measure, not a quality score.

### Assistant intervention choices

When help was requested, the assistant selected one of three response types:

- **Concept suggestion**: explains an idea or strategy without providing the
  complete code.
- **Code suggestion**: provides a smaller code example or partial coding help.
- **Direct code**: provides code that can be inserted more directly.
- **Choice count**: the number of times that response type was selected.
- **Choice share / percentage**: the percentage of all helper responses that
  used that response type. For example, `0.263` or `26.3%` means about 26 of
  every 100 helper responses were direct code.

The three shares should total approximately 100%. There is no universal “best”
choice: the purpose is to see whether empowerment changes the kind of assistance
provided.

### DPR and token-proxy values

- **DPR**: a discounted performance score that combines task success with the
  amount of assistance and participant effort. A successful solution with less
  reading and writing receives a higher score. A failed problem receives zero.
  Higher is better.
- **Adapted DPR proxy**: this study's approximate DPR value. It follows the DPR
  idea but uses an approximate token counter because exact historical token data
  was not saved. Treat it as an efficiency indicator, not an exact reproduction
  of the original DPR measure.
- **Gamma (`0.999`)**: the discount factor in the DPR calculation. Every extra
  unit of effort reduces the score slightly.
- **Read weight (`0.1`)**: reading assistant text counts as effort, but at a
  lower weight.
- **Write weight (`0.5`)**: newly written participant code counts as effort at a
  higher weight than reading.
- **Assistant tokens read proxy**: approximate number of assistant-response
  tokens the simulated programmer had to read.
- **Participant tokens written proxy**: approximate number of new code tokens
  written by the simulated programmer.
- **DPR measurement complete**: `1` means the available history contained all
  information expected for the proxy; `0` means some information—usually full
  direct-code content—was unavailable.
- **DPR incomplete rows**: number of problem rows for which that information was
  incomplete.

In simplified form:

```text
adapted DPR = passed × 0.999^(0.1 × tokens read + 0.5 × tokens written)
```

Example: a failed attempt has DPR `0`. Two successful attempts can both have a
high score, but the one requiring less reading and writing will score slightly
higher.

### Uncertainty and statistical values

- **Mean**: the arithmetic average. Add the values and divide by the number of
  observations.
- **Median**: the middle value after sorting. It is less affected by one very
  large or very small result.
- **SD / standard deviation**: how spread out individual values are. A larger SD
  means the results vary more.
- **SE / standard error**: how uncertain the estimated average is. A smaller SE
  means the average is estimated more precisely.
- **95% confidence interval (CI)**: a range of values compatible with the data
  and analysis method. A narrow interval means more precision; a wide interval
  means more uncertainty. It is not a guarantee that 95% of future results will
  fall inside the range.
- **Wilson 95% interval**: a confidence interval designed for a success
  percentage such as Pass@1. It behaves better than the simple
  `percentage ± error` calculation, especially with small datasets or success
  rates near 0% or 100%.
- **Run-cluster bootstrap 95% CI**: an uncertainty interval created by repeatedly
  resampling whole runs. Whole runs are kept together because attempts from the
  same run are related and should not be treated as independent participants.
- **NA / `null`**: the value was not available or was intentionally not
  calculated.

This pilot has few runs, so its confidence intervals may be wide.

### Experiment structure values

- **Run**: one complete experiment session containing several problems.
- **Block**: a group of five problems completed under one condition.
- **Period**: whether the block occurred first or second in the run.
- **AB**: normal condition first, empowered condition second.
- **BA**: empowered condition first, normal condition second.
- **Block order / sequence**: whether a run used AB or BA.
- **Run-level assignment**: the AB/BA order was randomized for the complete run.
  This is why the main statistical tests use runs as the experimental unit.
- **Problem position**: where a problem appeared within a run.
- **Problem ID/title**: the unique problem identifier and readable name.
- **Task difficulty**: the difficulty label stored in the problem metadata.
- **Task source**: where the problem came from.

### Model values

- **Assistant model**: the model that supplies assistance and chooses the
  intervention type.
- **Simulated programmer model**: the model acting as the programmer who edits,
  tests, and submits code.
- **Assistant-model group**: all completed runs that used the same assistant
  model. Results are calculated separately for each assistant model.
- **Simulated programmer models represented**: the programmer model or models
  present in that assistant-model group. This is shown for context because
  different programmer-model mixtures can also affect results.
- **Completed runs**: number of fully finished, balanced runs available for that
  assistant model.

### Failure-analysis values

- **Technical failure**: infrastructure failure such as a browser, Selenium,
  connection, or service problem. Partial results are kept for auditing but are
  excluded from model-performance calculations.
- **Model failure requires inclusion**: the model produced an invalid or empty
  action. Because this reflects model behavior, unfinished attempts are counted
  as failures.
- **Unfinished included as Pass@1 failure**: the run stopped for a nontechnical
  reason such as reaching its duration limit; missing tasks are counted as
  failed attempts.
- **Unclassified requires review**: the script could not confidently determine
  the failure type, so a person should inspect it.
- **Observed**: `1` means an actual problem result was recorded; `0` means the
  row represents an imputed unfinished failure.
- **Included in failure Pass@1**: `1` means the row contributes to the
  nontechnical failed-run performance calculation.

## Quick reading guide

When looking at a result, ask these questions in order:

1. **How large is the difference?** Read `empowered − normal`.
2. **Which direction is preferable?** Higher is generally better for Pass@1 and
   DPR; lower is generally more efficient for time, steps, and helper requests.
3. **How uncertain is it?** Read the 95% confidence interval.
4. **Does the interval include zero?** If yes, the data are compatible with both
   an increase and a decrease.
5. **How many runs and assistant models contributed?** Small counts mean results
   should be treated as exploratory.
