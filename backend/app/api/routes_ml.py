from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.schemas.lab import ExperimentProposal, ExperimentResult, ExplanationResult
from app.services import ml_service

router = APIRouter(prefix="/ml", tags=["ml-lab"])


class ProposeRequest(BaseModel):
    target_test: str = "Creatinine"


class RunRequest(BaseModel):
    input_values: dict[str, float] | None = None


@router.post("/experiments/propose", response_model=ExperimentProposal)
def propose_experiment(req: ProposeRequest):
    try:
        return ml_service.propose_experiment(req.target_test)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/experiments/{experiment_id}/run", response_model=ExperimentResult)
def run_experiment(experiment_id: str, req: RunRequest):
    try:
        return ml_service.run_experiment(experiment_id, req.input_values)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/experiments/{experiment_id}/run-automl")
def run_automl(experiment_id: str, req: RunRequest):
    """
    Run the full AutoML pipeline (Optuna hyperparameter search + baseline
    comparison + threshold-based classification metrics).

    Note: `req.input_values` is ignored here — AutoML runs on the whole
    training set. Use `/run` afterward with input_values to get an
    explanation for a specific prediction.
    """
    try:
        return ml_service.run_experiment_with_automl(
            experiment_id,
            n_trials_per_model=25,
        )
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get("/experiments/{experiment_id}")
def get_experiment(experiment_id: str):
    try:
        return ml_service.get_experiment_summary(experiment_id)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/explain/{prediction_id}", response_model=ExplanationResult)
def explain_prediction(prediction_id: str):
    try:
        return ml_service.explain(prediction_id)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))