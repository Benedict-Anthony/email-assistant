"""Conversation management API routes."""

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.core.database import get_database


router = APIRouter()


class ConversationCreate(BaseModel):
    participants: List[str]
    subject: Optional[str] = None


@router.get("/conversations")
async def list_conversations(status: Optional[str] = None, db=Depends(get_database)):
    query = {}
    if status:
        query["status"] = status
    cursor = db.conversations.find(query).sort("updated_at", -1).limit(100)
    items = [
        {
            "_id": str(doc.get("_id")),
            "participants": doc.get("participants", []),
            "status": doc.get("status", "active"),
            "updated_at": doc.get("updated_at"),
        }
        async for doc in cursor
    ]
    return items


@router.get("/conversations/{conversation_id}")
async def get_conversation(conversation_id: str, db=Depends(get_database)):
    doc = await db.conversations.find_one({"_id": conversation_id})
    if not doc:
        raise HTTPException(status_code=404, detail="Conversation not found")
    messages = [
        m
        async for m in db.messages.find({"conversation_id": conversation_id}).sort(
            "timestamp", 1
        )
    ]
    doc["messages"] = messages
    return doc


@router.post("/conversations", status_code=201)
async def create_conversation(payload: ConversationCreate, db=Depends(get_database)):
    conversation = {
        "_id": payload.subject or "thread_" + str(id(payload)),
        "participants": payload.participants,
        "messages": [],
        "current_actions": [],
        "status": "active",
    }
    await db.conversations.insert_one(conversation)
    return conversation
