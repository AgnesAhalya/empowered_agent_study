from typing import Any, Dict, Optional

from pydantic import BaseModel, Field


class CompletionRequest(BaseModel):
    prefix: str
    test_results: Optional[str] = None
    method: str = "normal_selector"
    problem_id: Optional[str] = "palindrome"
    participant_id: Optional[str] = "pilot"
    session_id: Optional[str] = None
    phase: Optional[str] = None
    task_position: Optional[int] = None
    client_timestamp_ms: Optional[int] = None
    task_elapsed_ms: Optional[int] = None


class CompletionResponse(BaseModel):
    suggestion: str
    raw_response: str
    selected_option: str
    selection_uncertainty: Optional[float] = None
    learning_support: Optional[float] = None
    method: str
    problem_id: Optional[str]
    model: str
    suggestion_length: int
    option_counts: Dict[str, int]
    option_percentages: Dict[str, float]
    option_total: int


class SubmissionRequest(BaseModel):
    problem_id: str
    participant_id: str = "pilot"
    method: str = "normal_selector"
    selected_option: Optional[str] = None
    code: str
    session_id: Optional[str] = None
    phase: Optional[str] = None
    task_position: Optional[int] = None
    client_timestamp_ms: Optional[int] = None
    task_elapsed_ms: Optional[int] = None
    run_id: Optional[str] = None


class ExperimentEventRequest(BaseModel):
    event_type: str
    participant_id: str = "pilot"
    session_id: str
    problem_id: Optional[str] = None
    method: Optional[str] = None
    phase: Optional[str] = None
    task_position: Optional[int] = None
    client_timestamp_ms: Optional[int] = None
    task_elapsed_ms: Optional[int] = None
    selected_option: Optional[str] = None
    code: Optional[str] = None
    code_length: Optional[int] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)
