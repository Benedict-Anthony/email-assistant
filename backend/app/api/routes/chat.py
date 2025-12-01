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
async def start_conversation(
    user_email: Optional[str] = None,
    session_id: Optional[str] = None,
    db=Depends(get_database),
):
    """
    Generate a new conversation ID for chat.
    
    Args:
        user_email: Optional user email to associate with the conversation
        session_id: Optional session ID for user identification (if not provided, will be generated)
    """
    conversation_id = f"chat_{uuid.uuid4().hex[:12]}"
    
    # Generate session_id if not provided
    if not session_id:
        session_id = f"session_{uuid.uuid4().hex[:16]}"
    
    conversation_doc = {
        "_id": conversation_id,
        "type": "chat",
        "session_id": session_id,
        "user_email": user_email,  # Store user email directly
        "created_at": datetime.now(timezone.utc).isoformat(),
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "messages": [],
        "active_sheet": None,
        "sheet_history": [],
    }
    
    # If user_email is provided, check for existing OAuth tokens and link them
    if user_email:
        oauth_token = await db.oauth_tokens.find_one({"user_email": user_email})
        if oauth_token:
            conversation_doc["oauth_user_email"] = user_email
            conversation_doc["oauth_connected_at"] = oauth_token.get("connected_at")
    
    await db.conversations.insert_one(conversation_doc)
    
    # Generate a default title
    title = f"Chat {conversation_id[-6:]}"
    await db.conversations.update_one(
        {"_id": conversation_id},
        {"$set": {"title": title}},
    )
    
    return {
        "conversation_id": conversation_id,
        "session_id": session_id,
        "title": title,
        "user_email": user_email,
        "has_oauth": bool(user_email and conversation_doc.get("oauth_user_email")),
    }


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
    session_id: Optional[str] = None,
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
    
    **Session Isolation:**
    If session_id is provided, it will be verified against the conversation's session_id
    to ensure users can only access their own conversations.
    """
    # Verify conversation exists
    conv = await db.conversations.find_one({"_id": conversation_id})
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    
    # Verify session isolation if session_id is provided
    if session_id and conv.get("session_id") != session_id:
        raise HTTPException(
            status_code=403,
            detail="Access denied: Session ID does not match conversation"
        )
    
    # Auto-detect and link OAuth tokens if user_email exists but oauth_user_email doesn't
    if conv.get("user_email") and not conv.get("oauth_user_email"):
        oauth_token = await db.oauth_tokens.find_one({"user_email": conv.get("user_email")})
        if oauth_token:
            await db.conversations.update_one(
                {"_id": conversation_id},
                {
                    "$set": {
                        "oauth_user_email": oauth_token.get("user_email"),
                        "oauth_connected_at": oauth_token.get("connected_at"),
                    }
                }
            )
            conv["oauth_user_email"] = oauth_token.get("user_email")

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
        
        # Add sheet information to response for UI
        conversation_after = await db.conversations.find_one({"_id": conversation_id})
        if conversation_after:
            active_sheet = conversation_after.get("active_sheet")
            if active_sheet:
                result["active_sheet"] = {
                    "sheet_id": active_sheet.get("sheet_id"),
                    "title": active_sheet.get("title"),
                    "url": active_sheet.get("url"),
                }
            # Add conversation title
            result["conversation_title"] = conversation_after.get("title", f"Chat {conversation_id[-6:]}")
        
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
    session_id: Optional[str] = None,
    user_email: Optional[str] = None,
    limit: Optional[int] = 50,
    db=Depends(get_database),
):
    """
    List chat conversations for a specific session or user.
    
    Args:
        session_id: Filter conversations by session ID (for session isolation)
        user_email: Filter conversations by user email
        limit: Maximum number of conversations to return
    """
    # Build query for session/user isolation
    query = {"type": "chat"}
    if session_id:
        query["session_id"] = session_id
    if user_email:
        query["user_email"] = user_email
    
    cursor = db.conversations.find(query).sort("updated_at", -1).limit(limit)

    conversations = []
    async for conv in cursor:
        # Count messages for this conversation
        message_count = await db.messages.count_documents(
            {"conversation_id": conv["_id"]}
        )
        conversations.append(
            {
                "conversation_id": conv["_id"],
                "session_id": conv.get("session_id"),
                "user_email": conv.get("user_email"),
                "created_at": conv.get("created_at"),
                "updated_at": conv.get("updated_at"),
                "message_count": message_count,
                "active_sheet": conv.get("active_sheet"),
                "title": conv.get("title", f"Chat {conv['_id'][-6:]}"),
                "has_oauth": bool(conv.get("oauth_user_email")),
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


@router.post(
    "/chat/{conversation_id}/check-sheet-access",
    summary="Check if Google Sheet access has been granted",
    description="""
    Check if access to a Google Sheet has been granted and notify the user.
    This endpoint should be called when the user indicates they've shared the sheet
    (e.g., after following sharing instructions).
    
    The system will:
    1. Check if access is now available
    2. If access is granted, load the sheet and notify the user
    3. If access is still not granted, provide updated instructions
    """,
    responses={
        200: {
            "description": "Access check result",
            "content": {
                "application/json": {
                    "example": {
                        "has_access": True,
                        "message": "Great news! I can now access your Google Sheet.",
                        "sheet_data": {
                            "sheet_id": "1abc123def456",
                            "title": "Example Sheet",
                            "row_count": 100,
                            "column_count": 5
                        }
                    }
                }
            },
        },
        404: {"description": "Conversation not found"},
    },
)
async def check_sheet_access(
    conversation_id: str,
    sheet_url: Optional[str] = Body(None, description="Google Sheet URL (optional, uses active sheet if not provided)"),
    db=Depends(get_database),
):
    """Check if Google Sheet access has been granted"""
    # Verify conversation exists
    conv = await db.conversations.find_one({"_id": conversation_id})
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")

    # Get sheet identifier (from request or active sheet)
    sheet_identifier = sheet_url
    if not sheet_identifier:
        active_sheet = conv.get("active_sheet")
        if active_sheet:
            sheet_identifier = active_sheet.get("url") or active_sheet.get("sheet_id")
    
    if not sheet_identifier:
        raise HTTPException(
            status_code=400,
            detail="No Google Sheet URL provided and no active sheet in conversation"
        )

    # Initialize chat engine
    engine = ChatEngine()

    # Check access and notify
    try:
        result = await engine.check_and_notify_sheet_access(
            conversation_id=conversation_id,
            sheet_identifier=sheet_identifier,
            db=db,
            conversation=conv,
        )
        
        # Log to README if access check failed
        if not result.get("has_access"):
            engine._log_error_to_readme(
                error_type="manual_access_check_failed",
                error_message=result.get("message", "Access check failed"),
                sheet_id=sheet_identifier,
                access_info=None,
                user_email=conv.get("oauth_user_email") if conv else None,
                conversation_id=conversation_id,
                full_error_response={
                    "error_type": "manual_access_check_failed",
                    "error_message": result.get("message"),
                    "sheet_identifier": sheet_identifier,
                    "note": "User manually triggered access check via API endpoint",
                    "result": result,
                },
            )
        
        return result
    except Exception as e:
        # Log exception to README
        engine._log_error_to_readme(
            error_type="access_check_exception",
            error_message=str(e),
            sheet_id=sheet_identifier,
            access_info=None,
            user_email=conv.get("oauth_user_email") if conv else None,
            conversation_id=conversation_id,
            full_error_response={
                "error_type": "access_check_exception",
                "error_message": str(e),
                "sheet_identifier": sheet_identifier,
                "note": "Exception occurred during manual access check",
            },
        )
        
        raise HTTPException(
            status_code=500,
            detail={"error": "Failed to check sheet access", "message": str(e)}
        )
