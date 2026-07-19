# Empowerment Study Protocol

## Objective

Evaluate whether empowerment-oriented prompting changes assistant intervention
behavior and improves users' perceived agency while preserving coding
performance.

## Shared Design

Each study session contains eight unique Python problems in their fixed study
order. Problems 1-4 form Block 1 and problems 5-8 form Block 2. One block uses
the normal assistant and the other uses the empowered assistant. Each problem
is attempted once.

The assistant selects one response type whenever help is requested:

- `concept_suggestion`: explanation or next step;
- `code_suggestion`: limited code-level guidance;
- `direct_code`: a complete solution inserted into the editor.

## Phase 1: LLM-Simulated Participant

**Research question.** Does empowerment-oriented prompting change assistant
intervention behavior while preserving coding-task performance?

**Method.** A separate LLM controls the coding interface. It reads the problem,
edits code, requests help, and runs tests. Every run contains the same eight
problems divided into two four-problem blocks. Block order is assigned as AB
(normal then empowered) or BA (empowered then normal).

Each automated run starts with cleared browser local storage so saved progress,
survey state, and problem position cannot carry over from an earlier run.

For multiple runs, AB and BA assignments are kept as balanced as possible and
randomly shuffled. With an odd number of runs, the additional assignment is
selected randomly. The simulated-participant model, assistant model, task
order, starter code, tests, step limit, and retry limit remain fixed.

**Recorded measures.** Response-type counts and percentages, assistant response
length, helper requests, simulated-user actions, code states, test attempts,
task success, steps, task time, retry attempts, and technical errors.

**Expected research output.** The results determine whether intervention
choices differ between conditions and whether any difference is accompanied by
preserved, improved, or reduced coding performance. No direction is assumed in
advance.

**Limitations.** An LLM does not reproduce human behavior. Results may depend
on the selected models and prompts, and eight short tasks do not represent all
programming work. This phase measures assistant behavior, not perceived agency.

## Phase 2: Human Participants

**Primary research question.** Does empowerment-oriented prompting improve
perceived agency compared with conventional helpfulness prompting during
LLM-assisted programming tasks?

**Secondary outcomes.** Assistant intervention behavior and coding performance.
Learning support and reliance are exploratory because the study does not
include delayed retention or transfer tests.

**Method.** Each participant completes the same two-block, eight-problem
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
  --duration-minutes 30
```

- `--runs` controls the number of independent eight-problem runs.
- `--decision-attempts` limits attempts to obtain one valid LLM JSON decision.
- `--duration-minutes` applies separately to each run; `0` disables the limit.
- There is no user-facing condition parameter.

## Results Storage

Every LLM run creates one folder under `selenium_runs/`:

```text
llm_pilot_001_run_001_20260719_214854_to_20260719_221032/
  result.jsonl
  submissions/
    01_llm_pilot_001_run_001_lcb_2727_normal_selector.py
    ...
    08_llm_pilot_001_run_001_lcb_2849_empowered_selector.py
```

`result.jsonl` is the authoritative append-only record. It contains a run-start
record, eight problem records, and a `run_finished` or `run_failed` record.
Multiple runs create separate folders within the same `selenium_runs/` parent.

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

## Items to Finalize

- Actual URLs and wording for all five human-study questionnaires.
- Participant population, sample size, recruitment, compensation, and ethics.
- Frozen assistant and simulated-participant model versions and settings.
- Task time limits, treatment of unsolved tasks, and statistical analysis plan.
