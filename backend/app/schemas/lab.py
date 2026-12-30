"""
Canonical data schemas for LabInsight AI.

These Pydantic models are the single shared contract between the API layer,
the deterministic services, and the agent's tool registry. Every tool the
LLM can call accepts/returns one of these models, which is what makes tool
calls type-checked instead of free-text.
"""
from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class ResultStatus(str, Enum):
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    UNKNOWN = "unknown"  # no reference range available - never guessed


class SpecimenType(str, Enum):
    BLOOD = "blood"
    URINE = "urine"
    OTHER = "other"


class LabResultRecord(BaseModel):
    """A single standardized laboratory measurement."""

    id: str
    patient_id: str
    timestamp: datetime
    test_name: str = Field(..., description="Raw test name as provided")
    standardized_test_name: str = Field(
        ..., description="Canonical name after synonym mapping"
    )
    value: float
    unit: str
    reference_low: Optional[float] = None
    reference_high: Optional[float] = None
    status: ResultStatus
    specimen_type: SpecimenType = SpecimenType.BLOOD
    source: str = Field(
        "upload", description="'upload', 'manual', or 'synthetic_demo'"
    )
    is_synthetic: bool = False


class UploadResponse(BaseModel):
    accepted: int
    rejected: int
    unrecognized_columns: list[str] = []
    warnings: list[str] = []
    results: list[LabResultRecord]


class TestHistory(BaseModel):
    test_name: str
    unit: str
    points: list[LabResultRecord]


class StatSummary(BaseModel):
    test_name: str
    n: int
    mean: float
    median: float
    std: float
    min: float
    max: float
    latest_value: Optional[float] = None
    latest_status: Optional[ResultStatus] = None


class ChangeSummary(BaseModel):
    test_name: str
    period: str
    first_value: float
    last_value: float
    absolute_change: float
    percent_change: float
    direction: str  # "increased" | "decreased" | "unchanged"
    data_sufficiency: str  # e.g. "sufficient", "only two points", "single point - no trend"


class OutlierPoint(BaseModel):
    result: LabResultRecord
    z_score: float
    is_outlier: bool


class CorrelationResult(BaseModel):
    test_a: str
    test_b: str
    pearson_r: Optional[float]
    n_paired_points: int
    note: Optional[str] = None  # e.g. "insufficient paired observations"


class ChartSpec(BaseModel):
    chart_type: str  # "trend" | "comparison" | "correlation"
    test_names: list[str]
    data: dict


# ---- ML ----

class MLTaskType(str, Enum):
    REGRESSION = "regression"


class ExperimentProposal(BaseModel):
    experiment_id: str
    target_test: str
    task_type: MLTaskType
    candidate_features: list[str]
    n_available_rows: int
    data_sufficiency_warning: Optional[str] = None
    recommended_metrics: list[str] = ["MAE", "RMSE", "R2"]
    dataset_is_synthetic: bool = True


class ModelResult(BaseModel):
    model_config = {"protected_namespaces": ()}

    model_name: str
    mae: float
    rmse: float
    r2: float


class ExperimentResult(BaseModel):
    model_config = {"protected_namespaces": ()}

    experiment_id: str
    prediction_id: str
    target_test: str
    features_used: list[str]
    model_results: list[ModelResult]
    best_model: str
    predicted_value: Optional[float] = None
    input_values: Optional[dict[str, float]] = None
    dataset_is_synthetic: bool = True
    disclaimer: str = (
        "This is a statistical estimate from a machine learning model, "
        "not a laboratory measurement or a clinical diagnosis."
    )


class FeatureContribution(BaseModel):
    feature: str
    contribution: float  # signed SHAP value (or permutation-importance fallback)


class ExplanationResult(BaseModel):
    prediction_id: str
    method: str  # "shap" | "permutation_importance"
    predicted_value: float
    contributions: list[FeatureContribution]
    note: str = (
        "These values describe how much each input influenced the model's "
        "prediction. They do not describe biological cause and effect."
    )


# ---- Agent / chat ----

class AgentAction(BaseModel):
    type: str  # e.g. "SHOW_TREND", "SHOW_PREDICTION", "SHOW_FEATURE_IMPORTANCE"
    payload: dict = {}


class ChatMessage(BaseModel):
    role: str  # "user" | "assistant" | "tool"
    content: str


class ChatRequest(BaseModel):
    session_id: str
    message: str
    selected_test: Optional[str] = None
    history: list[ChatMessage] = []


class ToolTrace(BaseModel):
    tool_name: str
    arguments: dict
    result_summary: str


class ChatResponse(BaseModel):
    message: str
    actions: list[AgentAction] = []
    tool_trace: list[ToolTrace] = []
    used_llm: bool = True  # False when the rule-based fallback responded


# ---- Reports ----

class ReportSection(BaseModel):
    title: str
    content: str
    is_medical_conclusion: bool = False  # always False by design; kept explicit for tests


class ReportResponse(BaseModel):
    generated_at: datetime
    sections: list[ReportSection]
    limitations: str = (
        "This report is educational and analytical. It is not a medical "
        "diagnosis and does not replace consultation with a qualified "
        "healthcare professional."
    )


class UrlIngestRequest(BaseModel):
    url: str
    patient_id: str = "ME"
    report_date: Optional[datetime] = None


class FileIngestRequest(BaseModel):
    patient_id: str = "ME"
    report_date: Optional[datetime] = None