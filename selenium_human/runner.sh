#!/bin/sh

.venv-selenium/bin/python selenium_human/run_llm_human_experiment.py \
  --url http://localhost:8000/study \
  --participant llm_pilot_001 \
  --problems all \
  "$@"
