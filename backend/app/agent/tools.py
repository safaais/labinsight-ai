"""
Tool registry for the Lab Orchestrator agent.

Every tool here is a thin, typed wrapper around a deterministic service
(app.services.*). The LLM only ever sees these signatures and their JSON
results - it never performs the underlying arithmetic, statistics, or model
training itself (see docs/architecture.md, Section 19). This module also
defines the Anthropic tool-use JSON schema so orchestrator.py can register
these functions with the API.
"""
from __future__ import annotations

from typing import Any, Callable

from app.schemas.lab import ChartSpec
from app.services import analytics_service, knowledge_service, ml_service, repository


def get_lab_results(test_name: str | None = None) -> dict:
    records = repository.all_records()
    if test_name:
        records = [r for r in records if r.standardized_test_name.lower() == test_name.lower()]
    return {
        "count": len(records),
        "results": [r.model_dump(mode="json") for r in records],
    }


def get_test_history(test_name: str) -> dict:
    records = repository.get_by_test_name(test_name)
    if not records:
        return {"error": f"No results found for '{test_name}'. Check the test name or upload data first."}
    return {
        "test_name": test_name,
        "unit": records[0].unit,
        "points": [r.model_dump(mode="json") for r in records],
    }


def get_reference_range(test_name: str) -> dict:
    records = repository.get_by_test_name(test_name)
    if not records:
        return {"error": f"No results found for '{test_name}'."}
    latest = records[-1]
    if latest.reference_low is None or latest.reference_high is None:
        return {
            "test_name": test_name,
            "reference_range_available": False,
            "note": "No reference range was provided with this result, so LabInsight AI cannot classify it as low/normal/high.",
        }
    return {
        "test_name": test_name,
        "reference_range_available": True,
        "low": latest.reference_low,
        "high": latest.reference_high,
        "unit": latest.unit,
    }


def calculate_statistics(test_name: str) -> dict:
    records = repository.get_by_test_name(test_name)
    if not records:
        return {"error": f"No results found for '{test_name}'."}
    return analytics_service.compute_statistics(test_name, records).model_dump(mode="json")


def calculate_change(test_name: str, period: str = "all") -> dict:
    records = repository.get_by_test_name(test_name)
    if not records:
        return {"error": f"No results found for '{test_name}'."}
    return analytics_service.compute_change(test_name, records, period).model_dump(mode="json")


def detect_outliers(test_name: str) -> dict:
    records = repository.get_by_test_name(test_name)
    if not records:
        return {"error": f"No results found for '{test_name}'."}
    points = analytics_service.detect_outliers(test_name, records)
    return {"test_name": test_name, "points": [p.model_dump(mode="json") for p in points]}


def calculate_correlation(test_a: str, test_b: str) -> dict:
    records_a = repository.get_by_test_name(test_a)
    records_b = repository.get_by_test_name(test_b)
    if not records_a or not records_b:
        return {"error": f"Need results for both '{test_a}' and '{test_b}'."}
    return analytics_service.compute_correlation(test_a, test_b, records_a, records_b).model_dump(mode="json")


def generate_chart(test_names: list[str], chart_type: str = "trend") -> dict:
    data: dict[str, Any] = {}
    for name in test_names:
        records = repository.get_by_test_name(name)
        data[name] = [{"timestamp": r.timestamp.isoformat(), "value": r.value} for r in records]
    spec = ChartSpec(chart_type=chart_type, test_names=test_names, data=data)
    return spec.model_dump(mode="json")


def propose_ml_experiment(target_test: str) -> dict:
    try:
        proposal = ml_service.propose_experiment(target_test)
        return proposal.model_dump(mode="json")
    except ValueError as e:
        return {"error": str(e)}


def run_ml_prediction(experiment_id: str, input_values: dict[str, float] | None = None) -> dict:
    try:
        result = ml_service.run_experiment(experiment_id, input_values)
        return result.model_dump(mode="json")
    except KeyError as e:
        return {"error": str(e)}


def explain_prediction(prediction_id: str) -> dict:
    try:
        explanation = ml_service.explain(prediction_id)
        return explanation.model_dump(mode="json")
    except KeyError as e:
        return {"error": str(e)}


def search_medical_knowledge(query: str) -> dict:
    entries = knowledge_service.search(query)
    if not entries:
        return {
            "found": False,
            "note": "No sufficiently relevant curated reference material was found for this query.",
        }
    return {
        "found": True,
        "entries": [{"topic": e.topic, "content": e.content, "source": e.source} for e in entries],
    }


# Registry mapping tool name -> callable, used by the orchestrator's execution loop.
TOOL_FUNCTIONS: dict[str, Callable[..., dict]] = {
    "get_lab_results": get_lab_results,
    "get_test_history": get_test_history,
    "get_reference_range": get_reference_range,
    "calculate_statistics": calculate_statistics,
    "calculate_change": calculate_change,
    "detect_outliers": detect_outliers,
    "calculate_correlation": calculate_correlation,
    "generate_chart": generate_chart,
    "propose_ml_experiment": propose_ml_experiment,
    "run_ml_prediction": run_ml_prediction,
    "explain_prediction": explain_prediction,
    "search_medical_knowledge": search_medical_knowledge,
}

# Anthropic tool-use JSON schemas. Kept alongside TOOL_FUNCTIONS so the two
# never drift apart.
TOOL_SCHEMAS: list[dict] = [
    {
        "name": "get_lab_results",
        "description": "Get all stored lab results, optionally filtered by test name.",
        "input_schema": {
            "type": "object",
            "properties": {"test_name": {"type": "string", "description": "Optional standardized test name filter"}},
        },
    },
    {
        "name": "get_test_history",
        "description": "Get the full historical series of results for one test.",
        "input_schema": {
            "type": "object",
            "properties": {"test_name": {"type": "string"}},
            "required": ["test_name"],
        },
    },
    {
        "name": "get_reference_range",
        "description": "Get the reference range for a test, as supplied with the data (never invented).",
        "input_schema": {
            "type": "object",
            "properties": {"test_name": {"type": "string"}},
            "required": ["test_name"],
        },
    },
    {
        "name": "calculate_statistics",
        "description": "Compute mean/median/std/min/max/latest for a test's history.",
        "input_schema": {
            "type": "object",
            "properties": {"test_name": {"type": "string"}},
            "required": ["test_name"],
        },
    },
    {
        "name": "calculate_change",
        "description": "Compute absolute and percent change between the first and latest value of a test.",
        "input_schema": {
            "type": "object",
            "properties": {
                "test_name": {"type": "string"},
                "period": {"type": "string", "description": "Descriptive label only, e.g. '1y'"},
            },
            "required": ["test_name"],
        },
    },
    {
        "name": "detect_outliers",
        "description": "Flag statistically unusual points in a test's history using z-scores.",
        "input_schema": {
            "type": "object",
            "properties": {"test_name": {"type": "string"}},
            "required": ["test_name"],
        },
    },
    {
        "name": "calculate_correlation",
        "description": "Compute the Pearson correlation between two tests' paired historical values.",
        "input_schema": {
            "type": "object",
            "properties": {"test_a": {"type": "string"}, "test_b": {"type": "string"}},
            "required": ["test_a", "test_b"],
        },
    },
    {
        "name": "generate_chart",
        "description": "Produce chart-ready data for one or more tests, for the UI to render.",
        "input_schema": {
            "type": "object",
            "properties": {
                "test_names": {"type": "array", "items": {"type": "string"}},
                "chart_type": {"type": "string", "enum": ["trend", "comparison", "correlation"]},
            },
            "required": ["test_names"],
        },
    },
    {
        "name": "propose_ml_experiment",
        "description": "Profile the available data and propose a prediction experiment for a target test. Does not train anything yet.",
        "input_schema": {
            "type": "object",
            "properties": {"target_test": {"type": "string"}},
            "required": ["target_test"],
        },
    },
    {
        "name": "run_ml_prediction",
        "description": "Train and compare models for a previously proposed experiment, and optionally predict a value from given inputs.",
        "input_schema": {
            "type": "object",
            "properties": {
                "experiment_id": {"type": "string"},
                "input_values": {"type": "object", "description": "Optional map of feature name to value"},
            },
            "required": ["experiment_id"],
        },
    },
    {
        "name": "explain_prediction",
        "description": "Get SHAP (or permutation-importance fallback) feature contributions for a specific prediction.",
        "input_schema": {
            "type": "object",
            "properties": {"prediction_id": {"type": "string"}},
            "required": ["prediction_id"],
        },
    },
    {
        "name": "search_medical_knowledge",
        "description": "Search the small curated educational knowledge base for general information about a test, unit, or lab concept. Not a general medical search.",
        "input_schema": {
            "type": "object",
            "properties": {"query": {"type": "string"}},
            "required": ["query"],
        },
    },
]
