"""OAuth2 API routes for Google Sheets authentication."""

import os
import secrets
from datetime import datetime, timezone, timedelta
from typing import Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from app.services.oauth2_service import OAuth2Service

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import RedirectResponse
from pydantic import BaseModel

from app.core.database import get_database

router = APIRouter()

# OAuth2 service will be initialized lazily
_oauth2_service = None


def get_oauth2_service():
    """Get OAuth2 service instance, initializing if needed (lazy import)"""
    global _oauth2_service
    if _oauth2_service is None:
        try:
            # Lazy import to avoid import errors if OAuth2 is not configured
            from app.services.oauth2_service import OAuth2Service
            _oauth2_service = OAuth2Service()
        except RuntimeError as e:
            # Log the error for debugging
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"OAuth2 service initialization failed: {str(e)}")
            # Check if it's a configuration issue
            from app.core.config import settings
            if not settings.google_oauth2_client_id or not settings.google_oauth2_client_secret:
                logger.error(
                    f"OAuth2 config check - client_id: {bool(settings.google_oauth2_client_id)}, "
                    f"client_secret: {bool(settings.google_oauth2_client_secret)}"
                )
            return None
        except Exception as e:
            # Catch any other import/initialization errors
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"OAuth2 service import/initialization error: {str(e)}")
            return None
    return _oauth2_service


class OAuth2StatusResponse(BaseModel):
    """OAuth2 connection status response"""

    connected: bool
    user_email: Optional[str] = None
    user_name: Optional[str] = None
    connected_at: Optional[str] = None


@router.get(
    "/oauth2/authorize",
    summary="Initiate OAuth2 authorization",
    description="Redirects user to Google OAuth2 consent screen",
    response_class=RedirectResponse,
)
async def authorize(
    conversation_id: Optional[str] = Query(None, description="Conversation ID to associate with auth"),
    db=Depends(get_database),
):
    """Initiate OAuth2 authorization flow"""
    print("\n" + "=" * 80)
    print("OAUTH2 AUTHORIZATION REQUEST")
    print("=" * 80)
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}")
    print(f"Conversation ID: {conversation_id}")
    print("=" * 80 + "\n")
    
    oauth2_service = get_oauth2_service()
    if oauth2_service is None:
        from app.core.config import settings
        error_detail = "OAuth2 is not configured. Please set GOOGLE_OAUTH2_CLIENT_ID and GOOGLE_OAUTH2_CLIENT_SECRET"
        if not settings.google_oauth2_client_id:
            error_detail += " (GOOGLE_OAUTH2_CLIENT_ID is missing)"
        if not settings.google_oauth2_client_secret:
            error_detail += " (GOOGLE_OAUTH2_CLIENT_SECRET is missing)"
        
        print(f"\n❌ OAUTH2 CONFIGURATION ERROR")
        print(f"Error: {error_detail}\n")
        raise HTTPException(status_code=503, detail=error_detail)

    # Generate state for CSRF protection
    state = secrets.token_urlsafe(32)
    print(f"Generated state: {state}")

    # Store state in database with conversation_id if provided
    if db is not None:
        state_doc = {
            "_id": f"oauth_state_{state}",
            "state": state,
            "conversation_id": conversation_id,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "expires_at": (
                datetime.now(timezone.utc).replace(second=0, microsecond=0)
                + timedelta(minutes=10)
            ).isoformat(),  # Expire in 10 minutes
        }
        await db.oauth_states.insert_one(state_doc)
        print(f"✓ State stored in database (expires in 10 minutes)")

    # Get authorization URL
    authorization_url = oauth2_service.get_authorization_url(state=state)
    print(f"\nAuthorization URL generated")
    print(f"Redirecting user to Google OAuth2 consent screen...")
    print(f"URL: {authorization_url[:100]}...\n")
    print("=" * 80 + "\n")

    return RedirectResponse(url=authorization_url)


@router.get(
    "/oauth2/callback",
    summary="OAuth2 callback handler",
    description="Handles OAuth2 callback and stores tokens",
    response_class=RedirectResponse,
)
async def callback(
    code: str = Query(..., description="Authorization code from Google"),
    state: Optional[str] = Query(None, description="State parameter for CSRF protection"),
    error: Optional[str] = Query(None, description="Error from OAuth2 provider"),
    db=Depends(get_database),
):
    """Handle OAuth2 callback"""
    import json
    import traceback
    
    # Print incoming request details
    print("\n" + "=" * 80)
    print("OAUTH2 CALLBACK - INCOMING REQUEST")
    print("=" * 80)
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}")
    print(f"Code: {code[:50]}..." if code and len(code) > 50 else f"Code: {code}")
    print(f"State: {state}")
    print(f"Error (from Google): {error}")
    print("=" * 80 + "\n")
    
    oauth2_service = get_oauth2_service()
    if oauth2_service is None:
        error_detail = "OAuth2 is not configured"
        print(f"\n❌ ERROR: {error_detail}\n")
        raise HTTPException(
            status_code=503,
            detail=error_detail,
        )

    # Check for errors from Google
    if error:
        error_detail = f"OAuth2 error from Google: {error}"
        print(f"\n❌ OAUTH2 ERROR FROM GOOGLE")
        print(f"Error: {error}")
        print(f"State: {state}")
        print(f"Full error details logged above\n")
        
        # Redirect to frontend with error
        from app.core.config import settings
        frontend_url = settings.frontend_url
        redirect_url = f"{frontend_url}/oauth2/callback?error={error}&state={state or ''}"
        print(f"Redirecting to: {redirect_url}\n")
        return RedirectResponse(url=redirect_url)

    # Verify state if provided
    conversation_id = None
    if state and db is not None:
        print(f"Verifying state: {state}")
        state_doc = await db.oauth_states.find_one({"_id": f"oauth_state_{state}"})
        if not state_doc:
            error_detail = "Invalid state parameter - possible CSRF attack or expired state"
            print(f"\n❌ STATE VERIFICATION FAILED")
            print(f"Error: {error_detail}")
            print(f"State provided: {state}")
            print(f"State document not found in database\n")
            
            # Invalid state
            from app.core.config import settings
            frontend_url = settings.frontend_url
            redirect_url = f"{frontend_url}/oauth2/callback?error=invalid_state"
            print(f"Redirecting to: {redirect_url}\n")
            return RedirectResponse(url=redirect_url)
        
        print(f"✓ State verified successfully")
        conversation_id = state_doc.get("conversation_id")
        print(f"Conversation ID: {conversation_id}")
        # Clean up state document
        await db.oauth_states.delete_one({"_id": f"oauth_state_{state}"})
        print("✓ State document cleaned up\n")

    try:
        print("Exchanging authorization code for tokens...")
        # Exchange code for tokens
        token_data = oauth2_service.exchange_code_for_tokens(
            authorization_code=code, state=state
        )
        
        print("\n" + "=" * 80)
        print("✅ OAUTH2 TOKEN EXCHANGE SUCCESSFUL")
        print("=" * 80)
        print(f"User Email: {token_data.get('user_email')}")
        print(f"User Name: {token_data.get('user_name')}")
        print(f"User ID: {token_data.get('user_id')}")
        print(f"Scopes: {token_data.get('scopes', [])}")
        print(f"Has Access Token: {bool(token_data.get('access_token'))}")
        print(f"Has Refresh Token: {bool(token_data.get('refresh_token'))}")
        print(f"Token URI: {token_data.get('token_uri')}")
        print(f"Expiry: {token_data.get('expiry')}")
        print("\nFull Token Data (sensitive fields masked):")
        safe_token_data = {
            "user_email": token_data.get("user_email"),
            "user_name": token_data.get("user_name"),
            "user_id": token_data.get("user_id"),
            "scopes": token_data.get("scopes", []),
            "token_uri": token_data.get("token_uri"),
            "expiry": token_data.get("expiry"),
            "access_token": f"{token_data.get('access_token', '')[:20]}..." if token_data.get('access_token') else None,
            "refresh_token": f"{token_data.get('refresh_token', '')[:20]}..." if token_data.get('refresh_token') else None,
            "client_id": token_data.get("client_id", "")[:20] + "..." if token_data.get("client_id") else None,
        }
        print(json.dumps(safe_token_data, indent=2))
        print("=" * 80 + "\n")

        # Store tokens in database
        if db is not None:
            print("Storing tokens in database...")
            # Check if user already has tokens
            existing = await db.oauth_tokens.find_one(
                {"user_email": token_data["user_email"]}
            )

            token_doc = {
                "user_email": token_data["user_email"],
                "user_name": token_data.get("user_name"),
                "user_id": token_data.get("user_id"),
                "access_token": token_data["access_token"],
                "refresh_token": token_data.get("refresh_token"),
                "token_uri": token_data.get("token_uri"),
                "client_id": token_data.get("client_id"),
                "client_secret": token_data.get("client_secret"),
                "scopes": token_data.get("scopes", []),
                "expiry": token_data.get("expiry"),
                "connected_at": datetime.now(timezone.utc).isoformat(),
                "updated_at": datetime.now(timezone.utc).isoformat(),
            }

            if existing:
                # Update existing tokens
                await db.oauth_tokens.update_one(
                    {"user_email": token_data["user_email"]},
                    {"$set": token_doc},
                )
            else:
                # Insert new tokens
                token_doc["_id"] = f"oauth_{token_data['user_email']}"
                await db.oauth_tokens.insert_one(token_doc)

            # Associate with conversation if provided
            if conversation_id:
                print(f"Associating OAuth2 connection with conversation: {conversation_id}")
                await db.conversations.update_one(
                    {"_id": conversation_id},
                    {
                        "$set": {
                            "oauth_user_email": token_data["user_email"],
                            "oauth_connected_at": datetime.now(timezone.utc).isoformat(),
                        }
                    },
                )
                print("✓ Conversation updated with OAuth2 email\n")

        print("=" * 80)
        print("✅ OAUTH2 CALLBACK COMPLETED SUCCESSFULLY")
        print("=" * 80)
        print(f"User: {token_data['user_email']}")
        print(f"Redirecting to frontend with success...")
        print("=" * 80 + "\n")
        
        # Redirect to frontend with success
        from app.core.config import settings
        frontend_url = settings.frontend_url
        redirect_url = f"{frontend_url}/oauth2/callback?success=true&email={token_data['user_email']}"
        print(f"Redirect URL: {redirect_url}\n")
        return RedirectResponse(url=redirect_url)

    except Exception as e:
        # Print full error details
        print("\n" + "=" * 80)
        print("❌ OAUTH2 CALLBACK ERROR")
        print("=" * 80)
        print(f"Error Type: {type(e).__name__}")
        print(f"Error Message: {str(e)}")
        print(f"\nFull Traceback:")
        print(traceback.format_exc())
        print("=" * 80)
        
        # Additional debugging info
        print("\nDebugging Information:")
        print(f"Code received: {code[:50]}..." if code and len(code) > 50 else f"Code: {code}")
        print(f"State: {state}")
        print(f"OAuth2 Service Available: {oauth2_service is not None}")
        print(f"Database Available: {db is not None}")
        print("=" * 80 + "\n")
        
        # Redirect to frontend with error
        from app.core.config import settings
        frontend_url = settings.frontend_url
        error_msg = str(e).replace(" ", "%20")
        redirect_url = f"{frontend_url}/oauth2/callback?error={error_msg}"
        print(f"Redirecting to: {redirect_url}\n")
        return RedirectResponse(url=redirect_url)


@router.get(
    "/oauth2/status",
    summary="Get OAuth2 connection status",
    description="Check if user has connected their Google account",
    response_model=OAuth2StatusResponse,
)
async def get_status(
    conversation_id: Optional[str] = Query(None, description="Conversation ID to check"),
    user_email: Optional[str] = Query(None, description="User email to check"),
    session_id: Optional[str] = Query(None, description="Session ID to check"),
    db=Depends(get_database),
):
    """
    Get OAuth2 connection status for a conversation, user email, or session.
    
    Priority:
    1. If conversation_id is provided, check that conversation's OAuth status
    2. If user_email is provided, check tokens for that email
    3. If session_id is provided, find conversations for that session and check their OAuth status
    4. Otherwise, return not connected
    """
    oauth2_service = get_oauth2_service()
    if oauth2_service is None:
        return OAuth2StatusResponse(connected=False)

    if db is None:
        return OAuth2StatusResponse(connected=False)

    user_email_to_check = None
    
    # Priority 1: Check conversation
    if conversation_id:
        conversation = await db.conversations.find_one({"_id": conversation_id})
        if conversation:
            # Check oauth_user_email first
            user_email_to_check = conversation.get("oauth_user_email")
            # If not set, check user_email and try to link OAuth tokens
            if not user_email_to_check and conversation.get("user_email"):
                oauth_token = await db.oauth_tokens.find_one({"user_email": conversation.get("user_email")})
                if oauth_token:
                    user_email_to_check = oauth_token.get("user_email")
                    # Auto-link OAuth to conversation
                    await db.conversations.update_one(
                        {"_id": conversation_id},
                        {
                            "$set": {
                                "oauth_user_email": user_email_to_check,
                                "oauth_connected_at": oauth_token.get("connected_at"),
                            }
                        }
                    )
    
    # Priority 2: Check user_email directly
    if not user_email_to_check and user_email:
        user_email_to_check = user_email
    
    # Priority 3: Check session_id
    if not user_email_to_check and session_id:
        # Find conversations for this session
        conversation = await db.conversations.find_one(
            {"session_id": session_id, "type": "chat"},
            sort=[("updated_at", -1)]
        )
        if conversation:
            user_email_to_check = conversation.get("oauth_user_email") or conversation.get("user_email")
            # If user_email exists but oauth_user_email doesn't, check for tokens
            if user_email_to_check and not conversation.get("oauth_user_email"):
                oauth_token = await db.oauth_tokens.find_one({"user_email": user_email_to_check})
                if oauth_token:
                    user_email_to_check = oauth_token.get("user_email")

    if not user_email_to_check:
        return OAuth2StatusResponse(connected=False)

    # Get token document
    token_doc = await db.oauth_tokens.find_one({"user_email": user_email_to_check})
    if not token_doc:
        return OAuth2StatusResponse(connected=False)

    return OAuth2StatusResponse(
        connected=True,
        user_email=token_doc.get("user_email"),
        user_name=token_doc.get("user_name"),
        connected_at=token_doc.get("connected_at"),
    )


@router.post(
    "/oauth2/revoke",
    summary="Revoke OAuth2 connection and logout",
    description="Revoke access, remove stored tokens, and clear session",
)
async def revoke(
    conversation_id: Optional[str] = Query(None, description="Conversation ID"),
    user_email: Optional[str] = Query(None, description="User email to revoke"),
    session_id: Optional[str] = Query(None, description="Session ID to revoke (logs out all conversations for this session)"),
    db=Depends(get_database),
):
    """
    Revoke OAuth2 connection and logout.
    
    Can revoke by:
    - conversation_id: Revoke OAuth for a specific conversation
    - user_email: Revoke OAuth for a specific user
    - session_id: Revoke OAuth for all conversations in a session
    """
    oauth2_service = get_oauth2_service()
    if oauth2_service is None:
        raise HTTPException(status_code=503, detail="OAuth2 is not configured")

    if db is None:
        raise HTTPException(status_code=500, detail="Database not available")

    # Determine which user email to revoke
    user_email_to_revoke = None
    
    if user_email:
        user_email_to_revoke = user_email
    elif conversation_id:
        conversation = await db.conversations.find_one({"_id": conversation_id})
        if conversation:
            user_email_to_revoke = conversation.get("oauth_user_email") or conversation.get("user_email")
    elif session_id:
        # Find all conversations for this session
        conversations = [
            conv async for conv in db.conversations.find(
                {"session_id": session_id, "type": "chat"}
            )
        ]
        if conversations:
            # Get user email from the most recent conversation
            user_email_to_revoke = conversations[0].get("oauth_user_email") or conversations[0].get("user_email")
    
    if not user_email_to_revoke:
        raise HTTPException(status_code=404, detail="No OAuth2 connection found")

    # Get token document
    token_doc = await db.oauth_tokens.find_one({"user_email": user_email_to_revoke})
    if not token_doc:
        raise HTTPException(status_code=404, detail="No OAuth2 connection found")

    # Revoke tokens at Google
    try:
        if token_doc.get("access_token"):
            oauth2_service.revoke_token(token_doc["access_token"])
        if token_doc.get("refresh_token"):
            oauth2_service.revoke_token(token_doc["refresh_token"])
    except Exception as e:
        # Log but continue even if revoke fails
        import logging
        logger = logging.getLogger(__name__)
        logger.warning(f"Failed to revoke token at Google: {str(e)}")

    # Remove from database
    await db.oauth_tokens.delete_one({"user_email": user_email_to_revoke})

    # Remove from conversations
    if session_id:
        # Remove OAuth from all conversations in this session
        await db.conversations.update_many(
            {"session_id": session_id, "type": "chat"},
            {"$unset": {"oauth_user_email": "", "oauth_connected_at": ""}},
        )
    elif conversation_id:
        # Remove OAuth from specific conversation
        await db.conversations.update_one(
            {"_id": conversation_id},
            {"$unset": {"oauth_user_email": "", "oauth_connected_at": ""}},
        )
    else:
        # Remove OAuth from all conversations for this user
        await db.conversations.update_many(
            {"oauth_user_email": user_email_to_revoke},
            {"$unset": {"oauth_user_email": "", "oauth_connected_at": ""}},
        )

    return {
        "success": True,
        "message": "OAuth2 connection revoked and logged out",
        "user_email": user_email_to_revoke,
    }


@router.get(
    "/oauth2/tokens/{user_email}",
    summary="Get OAuth2 tokens for a user",
    description="Get stored OAuth2 tokens (for internal use)",
)
async def get_tokens(
    user_email: str,
    db=Depends(get_database),
):
    """Get OAuth2 tokens for a user (internal use only)"""
    if db is None:
        return None

    token_doc = await db.oauth_tokens.find_one({"user_email": user_email})
    if not token_doc:
        return None

    # Return token data (excluding sensitive info in production)
    return {
        "user_email": token_doc.get("user_email"),
        "user_name": token_doc.get("user_name"),
        "scopes": token_doc.get("scopes", []),
        "connected_at": token_doc.get("connected_at"),
        "expiry": token_doc.get("expiry"),
        "has_refresh_token": bool(token_doc.get("refresh_token")),
    }


@router.get(
    "/oauth2/sheets/list",
    summary="List all user's Google Sheets",
    description="List all Google Sheets owned by or shared with the authenticated user",
)
async def list_user_sheets(
    user_email: Optional[str] = Query(None, description="User email (required if not in session)"),
    conversation_id: Optional[str] = Query(None, description="Conversation ID to get user email from"),
    session_id: Optional[str] = Query(None, description="Session ID to get user email from"),
    include_shared: bool = Query(True, description="Include sheets shared with the user"),
    db=Depends(get_database),
):
    """
    List all Google Sheets for a user.
    
    The app automatically has access to ALL sheets owned by or shared with the user,
    including new sheets created in the future, thanks to the OAuth2 scopes:
    - https://www.googleapis.com/auth/spreadsheets
    - https://www.googleapis.com/auth/drive
    """
    from app.services.google_drive_service import GoogleDriveService
    
    # Determine user email
    email_to_use = user_email
    
    if not email_to_use and conversation_id:
        conversation = await db.conversations.find_one({"_id": conversation_id})
        if conversation:
            email_to_use = conversation.get("oauth_user_email") or conversation.get("user_email")
    
    if not email_to_use and session_id:
        conversation = await db.conversations.find_one(
            {"session_id": session_id, "type": "chat"},
            sort=[("updated_at", -1)]
        )
        if conversation:
            email_to_use = conversation.get("oauth_user_email") or conversation.get("user_email")
    
    if not email_to_use:
        raise HTTPException(
            status_code=400,
            detail="user_email, conversation_id, or session_id must be provided"
        )
    
    try:
        drive_service = GoogleDriveService()
        sheets = await drive_service.list_user_sheets(
            email_to_use, db=db, include_shared=include_shared
        )
        return {
            "user_email": email_to_use,
            "sheets_count": len(sheets),
            "sheets": sheets,
        }
    except RuntimeError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error listing sheets: {str(e)}")


@router.get(
    "/oauth2/sheets/{sheet_id}/check",
    summary="Check access to a specific Google Sheet",
    description="Check if the user has access to a specific Google Sheet",
)
async def check_sheet_access(
    sheet_id: str,
    user_email: Optional[str] = Query(None, description="User email (required if not in session)"),
    conversation_id: Optional[str] = Query(None, description="Conversation ID to get user email from"),
    session_id: Optional[str] = Query(None, description="Session ID to get user email from"),
    db=Depends(get_database),
):
    """Check if user has access to a specific Google Sheet"""
    from app.services.google_drive_service import GoogleDriveService
    
    # Determine user email
    email_to_use = user_email
    
    if not email_to_use and conversation_id:
        conversation = await db.conversations.find_one({"_id": conversation_id})
        if conversation:
            email_to_use = conversation.get("oauth_user_email") or conversation.get("user_email")
    
    if not email_to_use and session_id:
        conversation = await db.conversations.find_one(
            {"session_id": session_id, "type": "chat"},
            sort=[("updated_at", -1)]
        )
        if conversation:
            email_to_use = conversation.get("oauth_user_email") or conversation.get("user_email")
    
    if not email_to_use:
        raise HTTPException(
            status_code=400,
            detail="user_email, conversation_id, or session_id must be provided"
        )
    
    try:
        drive_service = GoogleDriveService()
        access_info = await drive_service.check_sheet_access(sheet_id, email_to_use, db=db)
        return access_info
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error checking access: {str(e)}")


@router.get(
    "/oauth2/config-check",
    summary="Check OAuth2 configuration",
    description="Debug endpoint to check OAuth2 configuration status",
)
async def check_config():
    """Check OAuth2 configuration (for debugging)"""
    import os
    from app.core.config import settings

    env_client_id = os.getenv("GOOGLE_OAUTH2_CLIENT_ID")
    env_client_secret = os.getenv("GOOGLE_OAUTH2_CLIENT_SECRET")
    env_redirect_uri = os.getenv("GOOGLE_OAUTH2_REDIRECT_URI")

    settings_client_id = settings.google_oauth2_client_id
    settings_client_secret = settings.google_oauth2_client_secret
    settings_redirect_uri = settings.google_oauth2_redirect_uri

    oauth2_service_status = "Not initialized"
    try:
        oauth2_service = get_oauth2_service()
        if oauth2_service:
            oauth2_service_status = "Initialized successfully"
        else:
            oauth2_service_status = "Failed to initialize"
    except Exception as e:
        oauth2_service_status = f"Error: {str(e)}"

    return {
        "environment_variables": {
            "GOOGLE_OAUTH2_CLIENT_ID": {
                "set": bool(env_client_id),
                "value_preview": env_client_id[:20] + "..." if env_client_id and len(env_client_id) > 20 else env_client_id,
            },
            "GOOGLE_OAUTH2_CLIENT_SECRET": {
                "set": bool(env_client_secret),
                "value_preview": "***" if env_client_secret else None,
            },
            "GOOGLE_OAUTH2_REDIRECT_URI": {
                "set": bool(env_redirect_uri),
                "value": env_redirect_uri,
            },
        },
        "settings_class": {
            "google_oauth2_client_id": {
                "set": bool(settings_client_id),
                "value_preview": settings_client_id[:20] + "..." if settings_client_id and len(settings_client_id) > 20 else settings_client_id,
            },
            "google_oauth2_client_secret": {
                "set": bool(settings_client_secret),
                "value_preview": "***" if settings_client_secret else None,
            },
            "google_oauth2_redirect_uri": {
                "set": bool(settings_redirect_uri),
                "value": settings_redirect_uri,
            },
        },
        "oauth2_service": oauth2_service_status,
        "recommendations": [],
    }

