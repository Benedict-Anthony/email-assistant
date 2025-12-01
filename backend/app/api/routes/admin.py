"""Admin API routes for system management and testing."""

from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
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


@router.get("/admin/errors")
async def admin_errors(
    page: int = 1,
    page_size: int = 50,
    error_type: Optional[str] = None,
    db=Depends(get_database),
):
    """Get admin error logs, particularly Google Sheets access errors"""
    skip = (page - 1) * page_size
    query = {}
    if error_type:
        query["error_type"] = error_type
    
    # Try admin_errors collection first, fallback to usage_logs with error status
    try:
        cursor = db.admin_errors.find(query).sort("timestamp", -1).skip(skip).limit(page_size)
        errors = [e async for e in cursor]
        if errors:
            return {
                "page": page,
                "page_size": page_size,
                "total": await db.admin_errors.count_documents(query),
                "errors": errors,
            }
    except Exception:
        pass
    
    # Fallback: check usage_logs for errors
    query["status"] = "error"
    query["action"] = "admin_error"
    cursor = db.usage_logs.find(query).sort("timestamp", -1).skip(skip).limit(page_size)
    errors = [e async for e in cursor]
    
    return {
        "page": page,
        "page_size": page_size,
        "total": await db.usage_logs.count_documents(query),
        "errors": errors,
    }


@router.get("/admin/usage")
async def usage_summary(
    limit: int = 50,
    conversation_id: str | None = None,
    db=Depends(get_database),
):
    query = {}
    if conversation_id:
        query["conversation_id"] = conversation_id
    cursor = (
        db.usage_logs.find(query)
        .sort("timestamp", -1)
        .limit(min(limit, 200))
    )
    logs = [
        {
            "_id": log.get("_id"),
            "conversation_id": log.get("conversation_id"),
            "timestamp": log.get("timestamp"),
            "status": log.get("status"),
            "action": log.get("action"),
            "user_message": log.get("user_message"),
            "assistant_message": log.get("assistant_message"),
            "sheet_context": log.get("sheet_context"),
        }
        async for log in cursor
    ]
    return logs


@router.get("/admin/usage/{log_id}")
async def usage_detail(log_id: str, db=Depends(get_database)):
    log = await db.usage_logs.find_one({"_id": log_id})
    if not log:
        raise HTTPException(status_code=404, detail="Usage log not found")
    return log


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
