"""AI endpoints using Vertex AI Gemini.

Routes are defined without importing the Vertex SDK at module load, so that
FastAPI docs remain available even if the SDK/env isn't configured yet.
"""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.core.database import get_database


router = APIRouter()


class IntentRequest(BaseModel):
    conversation_id: str


@router.post("/ai/intent")
async def generate_intent(payload: IntentRequest, db=Depends(get_database)):
    from app.services.llm_engine import GeminiClient

    messages = [
        m
        async for m in db.messages.find(
            {"conversation_id": payload.conversation_id}
        ).sort("timestamp", 1)
    ]
    if not messages:
        raise HTTPException(
            status_code=404, detail="Conversation not found or no messages"
        )
    client = GeminiClient()
    return client.extract_intent(messages)


class SummaryRequest(BaseModel):
    conversation_id: str


@router.post("/ai/summarize")
async def summarize(payload: SummaryRequest, db=Depends(get_database)):
    from app.services.llm_engine import GeminiClient

    messages = [
        m
        async for m in db.messages.find(
            {"conversation_id": payload.conversation_id}
        ).sort("timestamp", 1)
    ]
    if not messages:
        raise HTTPException(
            status_code=404, detail="Conversation not found or no messages"
        )
    client = GeminiClient()
    return client.summarize_thread(messages)
