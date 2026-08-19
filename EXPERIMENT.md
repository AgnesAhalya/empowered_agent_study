# Empowerment Study Protocol

## Objective

Evaluate whether empowerment-oriented prompting changes assistant intervention
behavior and improves users' perceived agency while preserving coding
performance.

## Shared Design

Each study session contains ten unique Python problems in their fixed study
order. Problems 1-5 form Block 1 and problems 6-10 form Block 2. One block uses
the normal assistant and the other uses the empowered assistant. Each problem
is attempted once.

Each block contains one problem adapted from the human study in Ellis et al.:
Lava Trap is in Block 1 and Special Keyboard is in Block 2. The remaining four
problems in each block are from LiveCodeBench. Blocks are problem groups, not
fixed conditions: counterbalancing allows either block, and therefore either
reference-paper problem, to be attempted with the normal or empowered
assistant across participants.

The assistant selects one response type whenever help is requested:

- `concept_suggestion`: explanation or next step;
- `code_suggestion`: limited code-level guidance;
- `direct_code`: a complete solution inserted into the editor.

## Phase 1: LLM-Simulated Participant

**Research question.** Does empowerment-oriented prompting change assistant
intervention behavior while preserving coding-task performance?

**Method.** A separate LLM controls the coding interface. It reads the problem,
edits code, requests help, and runs tests. Every run contains the same ten
problems divided into two five-problem blocks. Block order is assigned as AB
(normal then empowered) or BA (empowered then normal).

Each automated run starts with cleared browser local storage so saved progress,
survey state, and problem position cannot carry over from an earlier run.

For multiple runs, AB and BA assignments are kept as balanced as possible and
randomly shuffled. With an odd number of runs, the additional assignment is
selected randomly. The simulated-participant model, assistant model, task
order, starter code, tests, time limit, and retry limit remain fixed. The runner
records the number of steps taken but does not impose a maximum step count;
each problem's allocated time is the execution constraint.

**Recorded measures.** Response-type counts and percentages, assistant response
length, helper requests, simulated-user actions, code states, test attempts,
task success, steps, task time, retry attempts, technical errors, and two
assistant self-estimates on 0-100 scales: selection uncertainty and predicted
learning support. Reports show the mean and valid-value count for each condition.
These self-estimates are exploratory model outputs; they are not calibrated
uncertainty estimates and do not measure actual human learning.

**Expected research output.** The results determine whether intervention
choices differ between conditions and whether any difference is accompanied by
preserved, improved, or reduced coding performance. No direction is assumed in
advance.

**Limitations.** An LLM does not reproduce human behavior. Results may depend
on the selected models and prompts, and ten short tasks do not represent all
programming work. This phase measures assistant behavior, not perceived agency.

### Statistical Analysis Plan

The primary performance outcome is whether each problem is passed on its first
study attempt (Pass@1). Because this outcome is binary and observations repeat
within runs and problems, the primary test is a mixed-effects logistic
regression. Condition (normal or empowered) is the main effect. Period,
AB/BA sequence, assistant model, simulated-participant model, and task
difficulty are included as fixed effects; run and problem receive random
intercepts. Report the adjusted condition effect, 95% confidence interval, and
p-value, together with the unadjusted success rates and their difference.

A paired t-test is reported only as a simple supplementary analysis. For each
completed run, first calculate the outcome separately across its five normal
problems and five empowered problems. Subtract the normal value from the
empowered value, then test whether the mean of these run-level differences is
zero. This pairing is appropriate because the two condition blocks belong to
the same run. It does not, however, fully account for problem difficulty,
period, model, or the binary form of Pass@1, so it is not the primary evidence
for the performance claim. The supplementary script also applies paired
t-tests to run-level helper requests, steps, duration, and the adapted DPR
proxy. These secondary tests are exploratory and should be interpreted with
their effect sizes and confidence intervals, not from p-values alone.

Response type is analyzed with a multinomial mixed-effects model. Count
outcomes such as helper requests and steps use Poisson or negative-binomial
mixed models, depending on overdispersion. Positively skewed continuous
outcomes such as duration and response length use log-transformed mixed models
or a prespecified robust alternative.

For Phase 2 questionnaire outcomes, a paired t-test may be used for a
predefined approximately continuous scale score when the within-participant
condition differences are reasonably symmetric and have no severe outliers.
Individual Likert items should not automatically be treated as continuous
scale scores; an ordinal mixed model is preferable for individual ordinal
items.

Statistical significance does not establish equivalence. Any claim that
empowered prompting preserves performance requires a noninferiority margin
chosen before examining the confirmatory results and a corresponding
noninferiority analysis. Incorrect and unfinished solutions remain failures;
only genuine technical failures are excluded and reported separately.

The implemented Phase 1 GLMM uses a Bayesian variational approximation and
therefore reports an odds ratio, 95% credible interval, adjusted probabilities,
and the posterior probability that the condition coefficient is positive. It
does not label a posterior probability as a frequentist p-value. If a
frequentist p-value is required by the final analysis specification, the same
fixed- and random-effects structure must instead be fitted with a validated
frequentist binomial-GLMM implementation, and that change should be documented.

## Phase 2: Human Participants

**Primary research question.** Does empowerment-oriented prompting improve
perceived agency compared with conventional helpfulness prompting during
LLM-assisted programming tasks?

**Secondary outcomes.** Assistant intervention behavior and coding performance.
Learning support and reliance are exploratory because the study does not
include delayed retention or transfer tests.

**Method.** Each participant completes the same two-block, ten-problem
protocol. Participant ID counterbalances whether Block 1 uses the normal or
empowered assistant. The condition name remains concealed in the interface.

Questionnaire sequence:

1. Baseline and pre-condition questionnaire before Block 1.
2. Post-condition questionnaire after Block 1.
3. Pre-condition questionnaire before Block 2.
4. Post-condition questionnaire after Block 2.
5. Final comparison questionnaire and debriefing.

The questionnaires measure confidence, understanding, perceived control,
ownership, relevance, over-assistance, independent ability, effort, enjoyment,
and assistant preference. Researcher-developed items must be piloted and must
not be described as a validated empowerment scale without validation.

**Interpretation.** Fewer helper requests support an empowerment interpretation
only when task performance, perceived learning, and perceived control do not
decline.

**Limitations.** Practice, unequal problem difficulty, prior experience,
self-report bias, and condition order may affect results. The study measures
short-term performance and cannot establish durable learning.

## Running Phase 1

Start the application, then run:

```bash
python selenium_human/run_llm_human_experiment.py \
  --participant llm_pilot_001 \
  --runs 4 \
  --problems all \
  --decision-attempts 3 \
  --problem-retries 1 \
  --duration-minutes 30
```

- `--runs` controls the number of independent ten-problem runs.
- `--decision-attempts` limits attempts to obtain one valid LLM JSON decision.
- `--problem-retries` retries recoverable UI-state, condition-assignment, and
  exhausted decision-generation errors without retrying configuration or
  authentication errors.
- `--duration-minutes` is the total problem-solving budget for one run. It is
  divided evenly across the selected problems. For example, `10` minutes with
  ten problems gives each problem a one-minute limit. A problem that exceeds
  its limit is recorded as failed with `stopped_reason=duration_limit_reached`,
  and the runner continues to the next problem. `0` disables the limit.
- There is no user-facing condition parameter.

### Running in GitHub Actions

The manual `Run cloud experiment` workflow rebuilds the fixed study dataset,
starts the application, runs Selenium with headless Chrome, and uploads the run
folders as a downloadable artifact. Add `OPENROUTER_API_KEY` as a repository
Actions secret before starting the workflow. Do not commit the key or `.env`.

## Results Storage

Every completed LLM run creates one folder under `selenium_runs/success/`:

```text
success/llm_pilot_001_run_001_20260719_214854_to_20260719_221032/
  result.jsonl
  llm_raw_runs/
    0001_paper_lava_trap_attempt_01.json
    ...
  submissions/
    01_llm_pilot_001_run_001_lcb_2727_normal_selector.py
    ...
    10_llm_pilot_001_run_001_lcb_2849_empowered_selector.py
```

`result.jsonl` is the authoritative append-only record. It contains a run-start
record, ten problem records, and a `run_finished` or `run_failed` record.
`llm_raw_runs/` contains one JSON audit file for every simulated-programmer LLM
API call, including the request payload, full provider response, parsed decision,
HTTP status, timestamps, and any retry error. API authorization headers and keys
are never written. Runner-forced deterministic actions do not create API-call files.
The directory is retained unchanged when an incomplete run is moved under
`selenium_runs/failed/`, and the `run_failed` record identifies its relative path.
Multiple completed runs create separate folders within the same
`selenium_runs/success/` parent.
If a run raises an exception, its partial `result.jsonl`, completed problem
records, submissions, error type, and traceback are retained under
`selenium_runs/failed/<run-name>_failed/`. Failed runs are therefore separated
from completed runs without discarding diagnostic data.

Human-study events are stored in `logs/experiment_events.jsonl`; human code
submissions remain in `submissions/`. Use pseudonymous participant IDs and
disclose collection of code and assistant responses in consent and data
management materials.

## Reference Basis

The design is inspired by Ellis et al., *Training LLM Agents to Empower
Humans*. The paper motivates evaluating control, intervention amount, and task
performance together. This prompt-based, explicit-help study is an extension,
not a replication, and the paper's findings do not determine the expected
result.

### Scope of the Reference-Problem Adaptation

This dataset includes function-based adaptations of the two human-study
problems published in Appendix E of Ellis et al.: *Lava Trap* and *Special
Keyboard*. The problem names, core rules, constraints, and published examples
are preserved.

This inclusion is not an exact replication of the paper's problem or
evaluation infrastructure:

- The paper presents standard-input/standard-output programs with `main()`
  starter code. This application requires named Python functions, so the tasks
  were converted to `lava_trap(...)` and `special_keyboard(...)`.
- The published examples are included as tests, together with additional local
  edge cases. The paper does not publish its complete test suite, so any
  undisclosed tests cannot be reproduced or claimed as replicated.
- Ellis et al. assigned human participants one of the two problems. This study
  instead places one adapted paper problem in each five-problem block and
  counterbalances the assistant condition assigned to each block.
- The descriptions are reformatted for this interface rather than reproduced
  verbatim.

Accordingly, reports should describe these records as "function-based
adaptations of the two human-study problems published in Appendix E of Ellis
et al.," not as an exact replication of the paper's complete problem set or
test infrastructure. The same fixed tests are used for a problem under both
assistant conditions; the normal/empowered assignment changes assistant
behavior, not evaluation criteria.

## Items to Finalize

- Actual URLs and wording for all five human-study questionnaires.
- Participant population, sample size, recruitment, compensation, and ethics.
- Frozen assistant and simulated-participant model versions and settings.
- Task time limits, treatment of unsolved tasks, and statistical analysis plan.
