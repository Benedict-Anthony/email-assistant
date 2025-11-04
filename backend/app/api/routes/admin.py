"""Admin API routes for system management and testing."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.core.database import get_database
from app.services.transport import (
    EmailMessage,
    SMSMessage,
    get_email_provider,
    get_sms_provider,
)


router = APIRouter()


@router.get("/admin/summary")
async def summary(db=Depends(get_database)):
    total_conversations = await db.conversations.count_documents({})
    active_actions = await db.actions.count_documents({"step": {"$ne": "confirm"}})
    pending_validations = await db.actions.count_documents({"step": "validate"})
    last_message = await db.messages.find({}).sort("timestamp", -1).to_list(1)
    last_email_received = last_message[0]["timestamp"] if last_message else None
    return {
        "total_conversations": total_conversations,
        "active_actions": active_actions,
        "pending_validations": pending_validations,
        "last_email_received": last_email_received,
    }


@router.get("/admin/logs")
async def logs(page: int = 1, page_size: int = 50, db=Depends(get_database)):
    skip = (page - 1) * page_size
    cursor = db.logs.find({}).sort("timestamp", -1).skip(skip).limit(page_size)
    return {"page": page, "logs": [l async for l in cursor]}


@router.get("/admin/heartbeat")
async def heartbeat():
    return {"ok": True, "time": datetime.now(timezone.utc).isoformat()}


class TestEmail(BaseModel):
    to: str
    subject: str
    body_text: str
    dry_run: bool = True


@router.post("/admin/test-email")
async def admin_test_email(payload: TestEmail):
    provider = get_email_provider()
    result = await provider.send(
        EmailMessage(
            to=payload.to, subject=payload.subject, body_text=payload.body_text
        ),
        dry_run=payload.dry_run,
    )
    return result


class TestSMS(BaseModel):
    to: str
    body_text: str
    dry_run: bool = True


@router.post("/admin/test-sms")
async def admin_test_sms(payload: TestSMS):
    provider = get_sms_provider()
    result = await provider.send(
        SMSMessage(to=payload.to, body_text=payload.body_text), dry_run=payload.dry_run
    )
    return result
