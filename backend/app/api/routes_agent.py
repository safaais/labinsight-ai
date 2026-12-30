from __future__ import annotations

from fastapi import APIRouter

from app.agent.orchestrator import run_chat
from app.schemas.lab import ChatRequest, ChatResponse

router = APIRouter(prefix="/agent", tags=["agent"])


@router.post("/chat", response_model=ChatResponse)
def chat(req: ChatRequest):
    return run_chat(req.message, req.selected_test, req.history)
