from __future__ import annotations

# Load environment variables BEFORE any other imports that might read them.
# orchestrator.py reads OPENAI_API_KEY at import time, so this must happen
# before importing app.api.* below.
from dotenv import load_dotenv

load_dotenv()

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import (
    routes_agent,
    routes_lab,
    routes_ml,
    routes_reports,
    routes_upload,
)

app = FastAPI(
    title="LabInsight AI API",
    description=(
        "Laboratory results analysis platform API. Educational and analytical "
        "only - not a diagnostic tool."
    ),
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(routes_upload.router)
app.include_router(routes_lab.router)
app.include_router(routes_ml.router)
app.include_router(routes_agent.router)
app.include_router(routes_reports.router)


@app.get("/health")
def health():
    return {"status": "ok"}