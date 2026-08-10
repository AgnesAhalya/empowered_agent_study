import json
import logging
import re
import time

from fastapi import APIRouter, HTTPException

from app.assistants.openrouter_client import METHOD_CONFIG, call_openrouter
from app.config import OPENROUTER_MODEL, PROBLEMS_DIR, SELENIUM_RUNS_DIR, SUBMISSIONS_DIR
from app.core.logger import (
    log_completion,
    log_experiment_event,
    log_submission,
    option_usage_summary,
    study_summary,
)
from app.core.metrics import compute_completion_metrics
from app.models.schemas import (
    CompletionRequest,
    CompletionResponse,
    ExperimentEventRequest,
    SubmissionRequest,
)
from app.runners.runner import run_function_tests


router = APIRouter()
LOGGER = logging.getLogger(__name__)
EXPERIMENT_REVISION = "20260811_empowered_self_estimates_v13"


@router.get("/")
def root():
    return {
        "name": "Soft-Empower Coding Study",
        "status": "running",
        "methods": list(METHOD_CONFIG.keys()),
        "model": OPENROUTER_MODEL,
    }


@router.get("/health")
def health():
    return {
        "status": "ok",
        "model": OPENROUTER_MODEL,
        "experiment_revision": EXPERIMENT_REVISION,
    }


@router.get("/stats/options")
def option_stats(
    participant_id: str | None = None,
    problem_id: str | None = None,
    method: str | None = None,
    model: str | None = None,
):
    usage = option_usage_summary(
        participant_id=participant_id,
        problem_id=problem_id,
        method=method,
        model=model,
    )

    return {
        "participant_id": participant_id,
        "problem_id": problem_id,
        "method": method,
        "model": model,
        "option_counts": usage["counts"],
        "option_percentages": usage["percentages"],
        "option_total": usage["total"],
    }


@router.get("/stats/summary")
def stats_summary(
    participant_id: str | None = None,
    method: str | None = None,
    model: str | None = None,
):
    summary = study_summary(
        participant_id=participant_id,
        method=method,
        model=model,
    )

    title_by_id = {}
    for path in PROBLEMS_DIR.glob("*.json"):
        try:
            with path.open("r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            continue

        # Skip metadata files such as study_manifest.json / study_problem_ids.json.
        if not isinstance(data, dict):
            continue

        problem_id = data.get("id")
        if problem_id:
            title_by_id[problem_id] = data.get("title") or problem_id

    for problem in summary["problems"]:
        problem_id = problem.get("problem_id")
        problem["title"] = title_by_id.get(problem_id, problem_id)

    return summary


@router.get("/problems")
def list_problems():
    problems = []

    for path in PROBLEMS_DIR.glob("*.json"):
        try:
            with path.open("r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            continue

        # Skip metadata files such as study_manifest.json / study_problem_ids.json.
        if not isinstance(data, dict):
            continue

        required_fields = ["id", "title", "description", "starter_code"]
        if not all(data.get(field) for field in required_fields):
            continue

        problems.append(
            {
                "id": data["id"],
                "title": data["title"],
                "description": data["description"],
                "starter_code": data["starter_code"],
            }
        )

    # Keep the curated study order so each reference-paper problem stays in
    # its assigned half instead of being moved by alphabetical sorting.
    manifest_path = PROBLEMS_DIR / "study_manifest.json"
    ordered_ids = []

    if manifest_path.exists():
        try:
            with manifest_path.open("r", encoding="utf-8") as f:
                manifest = json.load(f)
            ordered_ids = manifest.get("problem_ids", [])
        except (OSError, json.JSONDecodeError, AttributeError):
            ordered_ids = []

    order = {
        problem_id: index
        for index, problem_id in enumerate(ordered_ids)
    }
    problems.sort(
        key=lambda item: (
            order.get(item["id"], len(order)),
            item["id"],
        )
    )
    return {"problems": problems}


@router.get("/problems/{problem_id}")
def get_problem(problem_id: str):
    path = PROBLEMS_DIR / f"{problem_id}.json"

    if not path.exists():
        raise HTTPException(status_code=404, detail="Problem not found")

    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)

    return {
        "id": data["id"],
        "title": data["title"],
        "description": data["description"],
        "starter_code": data["starter_code"],
    }


@router.post("/complete", response_model=CompletionResponse)
def complete(req: CompletionRequest):
    request_started = time.perf_counter()
    problem_description = ""

    if req.problem_id:
        problem_path = PROBLEMS_DIR / f"{req.problem_id}.json"

        if problem_path.exists():
            with problem_path.open("r", encoding="utf-8") as f:
                problem = json.load(f)
                problem_description = problem.get("description", "")

    model_choice = call_openrouter(
        prefix=req.prefix,
        method=req.method,
        problem_description=problem_description,
        test_results=req.test_results or "",
    )

    suggestion = model_choice["suggestion"]
    selected_option = model_choice["selected_option"]
    selection_uncertainty = model_choice.get("selection_uncertainty")
    learning_support = model_choice.get("learning_support")
    raw_response = model_choice.get("raw_response", "")
    provider_audit = model_choice.get("provider_audit") or {}

    metrics = compute_completion_metrics(suggestion)

    log_completion(
        req=req,
        suggestion=suggestion,
        metrics=metrics,
        selected_option=selected_option,
        selection_uncertainty=selection_uncertainty,
        learning_support=learning_support,
        raw_response=raw_response,
        provider_audit=provider_audit,
    )

    if req.session_id:
        log_experiment_event(
            ExperimentEventRequest(
                event_type="helper_response",
                participant_id=req.participant_id or "pilot",
                session_id=req.session_id,
                problem_id=req.problem_id,
                method=req.method,
                phase=req.phase,
                task_position=req.task_position,
                client_timestamp_ms=req.client_timestamp_ms,
                task_elapsed_ms=req.task_elapsed_ms,
                selected_option=selected_option,
                code=req.prefix,
                metadata={"code_state": "before_assistance"},
            ),
            server_data={
                "suggestion": suggestion,
                "suggestion_length": metrics["suggestion_length"],
                "raw_response": raw_response,
                "selection_uncertainty": selection_uncertainty,
                "learning_support": learning_support,
                "usage": provider_audit.get("usage"),
                "provider_response_id": provider_audit.get("response_id"),
                "latency_ms": round((time.perf_counter() - request_started) * 1000),
            },
        )

    try:
        usage = option_usage_summary(
            participant_id=req.participant_id,
            problem_id=req.problem_id,
            method=req.method,
            model=OPENROUTER_MODEL,
        )
    except Exception:
        # Assistance has already been generated and durably logged. A secondary
        # statistics failure must not discard the helper response or fail the run.
        LOGGER.exception("Option statistics lookup failed after helper completion")
        counts = {
            "concept_suggestion": 0,
            "code_suggestion": 0,
            "direct_code": 0,
        }
        if selected_option in counts:
            counts[selected_option] = 1
        usage = {
            "counts": counts,
            "percentages": {
                option: (100.0 if option == selected_option else 0.0)
                for option in counts
            },
            "total": 1,
        }

    return CompletionResponse(
        suggestion=suggestion,
        raw_response=raw_response,
        selected_option=selected_option,
        selection_uncertainty=selection_uncertainty,
        learning_support=learning_support,
        method=req.method,
        problem_id=req.problem_id,
        model=OPENROUTER_MODEL,
        suggestion_length=metrics["suggestion_length"],
        option_counts=usage["counts"],
        option_percentages=usage["percentages"],
        option_total=usage["total"],
    )


@router.post("/submit")
def submit(req: SubmissionRequest):
    problem_path = PROBLEMS_DIR / f"{req.problem_id}.json"

    if not problem_path.exists():
        raise HTTPException(status_code=404, detail="Problem not found")

    with problem_path.open("r", encoding="utf-8") as f:
        problem = json.load(f)

    result = run_function_tests(req.code, problem)

    submission_dir = SUBMISSIONS_DIR
    if req.run_id:
        safe_run_id = re.sub(r"[^a-zA-Z0-9_.-]+", "_", req.run_id).strip("._")
        if not safe_run_id:
            raise HTTPException(status_code=400, detail="Invalid run ID")
        submission_dir = SELENIUM_RUNS_DIR / safe_run_id / "submissions"
        submission_dir.mkdir(parents=True, exist_ok=True)

    position_prefix = (
        f"{req.task_position:02d}_"
        if req.run_id and req.task_position is not None
        else ""
    )
    submission_name = re.sub(
        r"[^a-zA-Z0-9_.-]+",
        "_",
        f"{position_prefix}{req.participant_id}_{req.problem_id}_{req.method}.py",
    )
    submission_path = submission_dir / submission_name

    submission_path.write_text(req.code, encoding="utf-8")

    log_submission(req, result["passed"])

    if req.session_id:
        log_experiment_event(
            ExperimentEventRequest(
                event_type="test_completed",
                participant_id=req.participant_id,
                session_id=req.session_id,
                problem_id=req.problem_id,
                method=req.method,
                phase=req.phase,
                task_position=req.task_position,
                client_timestamp_ms=req.client_timestamp_ms,
                task_elapsed_ms=req.task_elapsed_ms,
                selected_option=req.selected_option,
                code=req.code,
                metadata={"code_state": "submitted"},
            ),
            server_data=result,
        )

    return result


@router.post("/events")
def record_event(event: ExperimentEventRequest):
    event_id = log_experiment_event(event)
    return {"recorded": True, "event_id": event_id}
