# LabInsight AI — Architecture

## Product concept

**"An AI data analyst for laboratory results"** — not a chatbot bolted onto a
dashboard. The user's lab data is a queryable dataset that an LLM
orchestrates tools against, not a blob of text an LLM reasons over directly.
The LLM's job is *intent → tool selection → synthesis*; every number shown
to the user was computed by deterministic Python or a validated ML model,
never invented by the LLM.

## Agent architecture

```
                        React UI
                           │
                           ▼
                        FastAPI
                           │
                           ▼
                  Lab Orchestrator (single
                  tool-calling agent)
                           │
        ┌──────────────┬───┴────┬─────────────┬──────────────┐
        ▼              ▼        ▼             ▼              ▼
   Data Service   Analytics  ML Service   XAI Service   Knowledge Service
  (deterministic) Service   (scikit-learn, (SHAP /        (curated
                 (stats)     FLAML*)       perm. imp.)     RAG)
```

**One orchestrator, not five LLM agents.** Statistics, ML training, and SHAP
are deterministic computations that don't benefit from their own LLM
reasoning loop. A single orchestrator calling well-defined tools gets the
same user-facing behavior as a multi-agent graph with far fewer moving
parts, and its tool-call trace is a single linear sequence — easier to
evaluate and debug than a graph of five agents handing off to each other.

The one place a second LLM pass is justified: **report generation**, where a
narrower "writer" prompt turns already-computed facts into prose, without
crowding the orchestrator's tool-selection prompt with long-form writing
instructions.

*(\*This MVP's `ml_service`/`pipeline.py` uses fixed baseline models
directly; FLAML-driven search is future work — see README "Future Work".)*

## Tool architecture

Tools are the actual contract between the LLM and the system — this is
where "the LLM never invents a number" is enforced structurally, not just
by prompting. Every tool has a strict typed input/output (Pydantic
schemas, shared with the API layer in `app/schemas/lab.py`).

`propose_ml_experiment` is deliberately separate from `run_ml_prediction`:
it lets the agent show the user what it's about to do (target, predictors,
expected metrics) and get confirmation before spending any compute.

Every tool result destined for the user can carry a data-sufficiency /
confidence note (e.g. "only two data points," "no reference range
provided") so the orchestrator's explanation reflects real uncertainty
instead of glossing over it.

**Guardrails live in two places**, not one: a system-prompt constraint on
the orchestrator, *and* an independent output check
(`app/agent/guardrails.py`) that runs on the final text regardless of what
the LLM produced. Prompting alone is not reliable enough for a project
making medical-safety claims — the output check is what makes "the agent
must not diagnose" testable (`backend/tests/test_guardrails.py`) rather
than aspirational.

## Frontend architecture

The agent's chat response is a structured payload
(`{ message, actions: [{ type, payload }] }`), not raw text. The frontend
dispatches `actions` to update the relevant panel (e.g. `SHOW_TREND` scrolls
Trends to a test), so the assistant can visibly drive the dashboard rather
than just answer beside it. State management is plain React context
(`LabDataContext`) — the state surface (results, selected test, chat
history) is small enough that Redux would be unwarranted ceremony.

## ML / explainability design

- **Patient-level train/test splitting is mandatory** (`GroupShuffleSplit`
  on `patient_id`) — a random row-level split would leak a patient's
  repeated visits across train and test.
- **Target choice — Creatinine from BMP, not Hematocrit from CBC.**
  Hematocrit is near-deterministically derivable from Hemoglobin/MCHC in
  many analyzers (Hct ≈ Hgb × 3), so "predicting" it would just recover an
  instrument formula, not learn anything. Creatinine's relationship to the
  rest of the BMP panel (Sodium, Potassium, Chloride, CO2, BUN, Glucose) is
  physiological, not algebraic — see `data/README.md` for the full dataset
  investigation.
- **Baseline models only** (Ridge, Random Forest, Gradient Boosting) — no
  deep learning, since the dataset size and tabular structure don't justify
  it.
- **Explainability**: SHAP first, with a permutation-importance fallback if
  SHAP is unavailable, so the feature is never simply missing. Every
  explanation is worded as "influence on the model's prediction," never as
  biological cause.

## RAG / knowledge base

Deliberately small and curated (`app/services/knowledge_service.py`) —
general test/unit/reference-range education, not a general medical corpus.
Retrieval uses TF-IDF cosine similarity rather than an external embeddings
API, so it works fully offline with no extra API key, and returns nothing
(rather than a weak guess) below a similarity threshold.

## Agent framework / provider choice

The orchestrator talks directly to the Anthropic Messages API with tool use
(`app/agent/orchestrator.py`). If no `ANTHROPIC_API_KEY` is configured, a
deterministic rule-based fallback (`_fallback_response`) covers the most
common intents, so the rest of the app (data, analytics, ML, XAI) stays
fully demoable without any external dependency — this is surfaced to the
frontend via `used_llm: false` rather than hidden.

A dedicated agent framework (PydanticAI, LangGraph, etc.) was evaluated and
is a reasonable upgrade path once the tool registry grows, but the current
scope doesn't yet need the extra dependency — the same typed-schema
discipline is already enforced via the shared `app/schemas/lab.py` models.

## What's out of scope for v1 (see README → Future Work)

- FLAML/AutoGluon-driven AutoML search
- PDF lab report ingestion
- MCP server wrapping the tool registry
- A persistent database (currently in-memory; see
  `app/services/repository.py`)
