"""Action management API routes."""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.core.database import get_database


router = APIRouter()


class ActionCreate(BaseModel):
    conversation_id: str
    resource_type: str
    operation: str
    params: Dict[str, Any]


@router.get("/actions")
async def list_actions(conversation_id: Optional[str] = None, db=Depends(get_database)):
    query = {"conversation_id": conversation_id} if conversation_id else {}
    cursor = db.actions.find(query).sort("created_at", -1)
    return [a async for a in cursor]


@router.post("/actions", status_code=201)
async def create_action(payload: ActionCreate, db=Depends(get_database)):
    action_id = f"act_{int(datetime.now(timezone.utc).timestamp()*1000)}"
    doc = {
        "_id": action_id,
        "conversation_id": payload.conversation_id,
        "step": "validate",
        "resource_type": payload.resource_type,
        "operation": payload.operation,
        "params": payload.params,
        "confirmed": False,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.actions.insert_one(doc)
    return doc


class ActionUpdate(BaseModel):
    step: Optional[str] = None
    confirmed: Optional[bool] = None


@router.patch("/actions/{action_id}")
async def update_action(
    action_id: str, payload: ActionUpdate, db=Depends(get_database)
):
    update = {k: v for k, v in payload.dict().items() if v is not None}
    if not update:
        return {"updated": False}
    update["updated_at"] = datetime.now(timezone.utc).isoformat()
    await db.actions.update_one({"_id": action_id}, {"$set": update})
    return {"updated": True}
