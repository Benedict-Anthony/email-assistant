"""Chat API routes for LLM-powered conversations."""

import uuid
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Body, Depends, HTTPException
from pydantic import BaseModel, Field

from app.core.database import get_database
from app.services.chat_engine import ChatEngine


router = APIRouter()


class ChatMessage(BaseModel):
    """JSON request body for chat"""

    message: str = Field(..., description="User's message/question")
    google_sheets_url: Optional[str] = Field(
        None,
        description="Optional Google Sheets URL or ID",
        example="https://docs.google.com/spreadsheets/d/1abc123def456/edit",
    )

    class Config:
        json_schema_extra = {
            "examples": [
                {
                    "message": "Hello, how can you help me?",
                    "google_sheets_url": None,
                },
                {
                    "message": "What columns are in this sheet?",
                    "google_sheets_url": "https://docs.google.com/spreadsheets/d/1abc123def456/edit",
                },
            ]
        }


class ChatResponse(BaseModel):
    """Chat response model"""

    conversation_id: str
    message: str
    action: Optional[str] = None
    status: Optional[str] = "info"
    needs_clarification: Optional[bool] = False
    clarification_question: Optional[str] = None


@router.post(
    "/chat/start",
    status_code=201,
    summary="Start a new chat conversation",
    description="Creates a new conversation and returns a unique conversation_id for use in chat endpoint",
    response_description="Returns the generated conversation ID",
    responses={
        201: {
            "description": "Conversation created successfully",
            "content": {
                "application/json": {
                    "example": {"conversation_id": "chat_7b813d3346d5"}
                }
            },
        }
    },
)
async def start_conversation(db=Depends(get_database)):
    """Generate a new conversation ID for chat"""
    conversation_id = f"chat_{uuid.uuid4().hex[:12]}"
    conversation_doc = {
        "_id": conversation_id,
        "type": "chat",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "messages": [],
        "active_sheet": None,
        "sheet_history": [],
    }
    await db.conversations.insert_one(conversation_doc)
    
    # Generate a default title
    title = f"Chat {conversation_id[-6:]}"
    await db.conversations.update_one(
        {"_id": conversation_id},
        {"$set": {"title": title}},
    )
    
    return {"conversation_id": conversation_id, "title": title}


@router.post(
    "/chat/{conversation_id}",
    response_model=dict,
    responses={
        200: {
            "description": "Chat response with assistant message",
            "content": {
                "application/json": {
                    "example": {
                        "conversation_id": "chat_7b813d3346d5",
                        "message": "Hello! I can help you work with Google Sheets.",
                    }
                }
            },
        },
        400: {"description": "Invalid request"},
        403: {"description": "Permission denied - Cannot access Google Sheet"},
        404: {"description": "Conversation not found"},
        503: {
            "description": "Service unavailable - Unable to access Google Sheet (network/SSL error)"
        },
    },
    summary="Chat with LLM assistant (continues existing or starts new conversation)",
    description="""
    Chat endpoint with Google Sheets support via URL.
    
    **Continues existing conversations:** Use an existing `conversation_id` to continue a previous chat.
    Use `/chat/list` to see all conversations, or `/chat/{conversation_id}/history` to view a conversation's history.
    
    **Request format:**
    - Content-Type: `application/json`
    - Body: `{"message": "your question", "google_sheets_url": "optional url"}`
    
    **Response includes:**
    - `message`: Assistant's response
    - `action`: What the assistant decided to do (`respond`, `clarify`, `execute`)
    - `status`: High-level outcome (success, warning, error, needs_sheet, info)
    - `needs_clarification`: True if LLM needs more info
    - `clarification_question`: Populated when more detail is required
    """,
)
async def chat(
    conversation_id: str,
    chat_body: ChatMessage = Body(
        ...,
        description="JSON body for chat (Content-Type: application/json)",
        examples=[
            {
                "message": "Hello, how can you help me to edit an excel sheet?",
                "google_sheets_url": None,
            },
            {
                "message": "What columns are in this sheet?",
                "google_sheets_url": "https://docs.google.com/spreadsheets/d/1abc123def456/edit",
            },
        ],
    ),
    db=Depends(get_database),
):
    """
    Process chat message with optional Google Sheets URL.

    **Example usage:**

    ```json
    {
      "message": "What columns are in this sheet?",
      "google_sheets_url": "https://docs.google.com/spreadsheets/d/1abc123/edit"
    }
    ```
    """
    # Verify conversation exists
    conv = await db.conversations.find_one({"_id": conversation_id})
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")

    # Extract message and optional Google Sheets URL
    chat_message = chat_body.message
    file_data = None
    file_type = None

    if chat_body.google_sheets_url:
        file_data = chat_body.google_sheets_url
        file_type = "google_sheets"

    # Initialize chat engine
    engine = ChatEngine()

    # Process chat message
    try:
        result = await engine.process_message(
            conversation_id=conversation_id,
            message=chat_message,
            file_data=file_data,
            file_type=file_type,
            db=db,
        )
        return result
    except RuntimeError as e:
        # Handle sheet processing errors gracefully
        error_msg = str(e)
        # Check if it's an SSL/TLS error (likely network/access issue)
        if (
            "SSL/TLS connection error" in error_msg
            or "EOF occurred in violation of protocol" in error_msg
        ):
            raise HTTPException(
                status_code=503,
                detail={
                    "error": "Unable to access Google Sheet",
                    "message": "There was an SSL/TLS connection error while trying to access the Google Sheet. This could be due to network connectivity issues, firewall settings, or the sheet not being shared with the service account.",
                    "details": error_msg,
                    "suggestion": "Please ensure:\n1. The Google Sheet is shared with the service account email\n2. Your network connection is stable\n3. Try again after a few moments",
                },
            )
        # Check if it's a permission or not found error
        elif "Permission denied" in error_msg or "not found" in error_msg:
            raise HTTPException(
                status_code=403,
                detail={
                    "error": "Cannot access Google Sheet",
                    "message": error_msg,
                    "suggestion": "Please ensure the Google Sheet is shared with the service account email address",
                },
            )
        # Other errors
        else:
            raise HTTPException(
                status_code=400,
                detail={"error": "Error processing Google Sheet", "message": error_msg},
            )


@router.get(
    "/chat/list",
    summary="List all chat conversations",
    description="Returns a list of all chat conversations ordered by most recent first",
    responses={
        200: {
            "description": "List of chat conversations",
            "content": {
                "application/json": {
                    "example": [
                        {
                            "conversation_id": "chat_7b813d3346d5",
                            "created_at": "2025-01-15T10:00:00Z",
                            "updated_at": "2025-01-15T10:05:00Z",
                            "message_count": 5,
                        }
                    ]
                }
            },
        }
    },
)
async def list_chat_conversations(
    limit: Optional[int] = 50,
    db=Depends(get_database),
):
    """List all chat conversations"""
    cursor = db.conversations.find({"type": "chat"}).sort("updated_at", -1).limit(limit)

    conversations = []
    async for conv in cursor:
        # Count messages for this conversation
        message_count = await db.messages.count_documents(
            {"conversation_id": conv["_id"]}
        )
        conversations.append(
            {
                "conversation_id": conv["_id"],
                "created_at": conv.get("created_at"),
                "updated_at": conv.get("updated_at"),
                "message_count": message_count,
                "active_sheet": conv.get("active_sheet"),
                "title": conv.get("title", f"Chat {conv['_id'][-6:]}"),
            }
        )

    return conversations


@router.get(
    "/chat/{conversation_id}/history",
    summary="Get chat conversation history",
    description="Retrieves all messages in a chat conversation",
    responses={
        200: {
            "description": "Chat conversation with full message history",
            "content": {
                "application/json": {
                    "example": {
                        "conversation_id": "chat_7b813d3346d5",
                        "created_at": "2025-01-15T10:00:00Z",
                        "updated_at": "2025-01-15T10:05:00Z",
                        "messages": [
                            {
                                "_id": "msg_123",
                                "sender": "user",
                                "message": "Hello",
                                "timestamp": "2025-01-15T10:00:00Z",
                            },
                            {
                                "_id": "msg_124",
                                "sender": "assistant",
                                "message": "Hi! How can I help?",
                                "timestamp": "2025-01-15T10:00:05Z",
                            },
                        ],
                    }
                }
            },
        },
        404: {"description": "Conversation not found"},
    },
)
async def get_chat_history(
    conversation_id: str,
    db=Depends(get_database),
):
    """Get full chat history for a conversation"""
    # Verify conversation exists
    conv = await db.conversations.find_one({"_id": conversation_id})
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")

    # Get all messages for this conversation
    messages = [
        {
            "_id": m.get("_id"),
            "sender": m.get("sender"),
            "message": m.get("message", m.get("body_text", "")),
            "timestamp": m.get("timestamp"),
            "has_file": m.get("has_file", False),
            "file_type": m.get("file_type"),
            "needs_clarification": m.get("needs_clarification", False),
            "action": m.get("action"),
            "status": m.get("status"),
            "sheet_reference": m.get("sheet_reference"),
        }
        async for m in db.messages.find({"conversation_id": conversation_id}).sort(
            "timestamp", 1
        )
    ]

    return {
        "conversation_id": conversation_id,
        "created_at": conv.get("created_at"),
        "updated_at": conv.get("updated_at"),
        "message_count": len(messages),
        "messages": messages,
    }


@router.delete(
    "/chat/{conversation_id}",
    status_code=200,
    summary="Delete a chat conversation",
    description="Deletes a conversation and all its associated messages",
    responses={
        200: {
            "description": "Conversation deleted successfully",
            "content": {
                "application/json": {
                    "example": {"success": True, "message": "Conversation deleted"}
                }
            },
        },
        404: {"description": "Conversation not found"},
    },
)
async def delete_conversation(
    conversation_id: str,
    db=Depends(get_database),
):
    """Delete a conversation and all its messages"""
    # Verify conversation exists
    conv = await db.conversations.find_one({"_id": conversation_id})
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")

    # Delete all messages for this conversation
    await db.messages.delete_many({"conversation_id": conversation_id})

    # Delete the conversation
    await db.conversations.delete_one({"_id": conversation_id})

    return {"success": True, "message": "Conversation deleted"}
