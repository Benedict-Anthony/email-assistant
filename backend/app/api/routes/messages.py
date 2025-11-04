"""Message management API routes."""

from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.core.database import get_database


router = APIRouter()


class InboundMessage(BaseModel):
    message_id: str
    thread_id: Optional[str] = None
    sender: str
    to: List[str]
    subject: Optional[str] = None
    body_text: Optional[str] = None
    attachments: Optional[list] = None


@router.post("/messages/inbound", status_code=202)
async def receive_inbound_email(payload: InboundMessage, db=Depends(get_database)):
    conversation_id = payload.thread_id or f"thread_{payload.message_id}"
    # upsert conversation
    await db.conversations.update_one(
        {"_id": conversation_id},
        {
            "$setOnInsert": {
                "_id": conversation_id,
                "participants": [payload.sender] + payload.to,
                "status": "active",
                "created_at": datetime.now(timezone.utc).isoformat(),
            },
            "$set": {"updated_at": datetime.now(timezone.utc).isoformat()},
        },
        upsert=True,
    )

    message_doc = {
        "_id": payload.message_id,
        "conversation_id": conversation_id,
        "sender": payload.sender,
        "recipients": payload.to,
        "subject": payload.subject,
        "body_text": payload.body_text,
        "attachments": payload.attachments or [],
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    await db.messages.insert_one(message_doc)

    # naive intent stub
    return {"accepted": True, "conversation_id": conversation_id}


@router.get("/conversations/{conversation_id}/messages")
async def list_messages(conversation_id: str, db=Depends(get_database)):
    cursor = db.messages.find({"conversation_id": conversation_id}).sort("timestamp", 1)
    return [m async for m in cursor]


class ReplyPayload(BaseModel):
    body_text: Optional[str] = None


@router.post("/conversations/{conversation_id}/reply", status_code=201)
async def reply_conversation(
    conversation_id: str, payload: ReplyPayload, db=Depends(get_database)
):
    # Very simple context-aware reply: include last 3 messages subjects/senders
    last_messages = (
        await db.messages.find({"conversation_id": conversation_id})
        .sort("timestamp", -1)
        .to_list(3)
    )
    context_summary = "; ".join(
        [
            f"{m.get('sender')}: {m.get('subject') or (m.get('body_text') or '')[:40]}"
            for m in reversed(last_messages)
        ]
    )
    reply_body = payload.body_text or f"Acknowledged. Context: {context_summary}"
    msg_id = f"bot_{int(datetime.now(timezone.utc).timestamp()*1000)}"
    message_doc = {
        "_id": msg_id,
        "conversation_id": conversation_id,
        "sender": "bot@assistant.com",
        "recipients": [],
        "subject": "Re:",
        "body_text": reply_body,
        "attachments": [],
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    await db.messages.insert_one(message_doc)
    await db.conversations.update_one(
        {"_id": conversation_id},
        {"$set": {"updated_at": datetime.now(timezone.utc).isoformat()}},
    )
    return {"message_id": msg_id, "body_text": reply_body}
