# Complete Google OAuth2 Implementation Guide

## Overview

This document describes the complete Google OAuth2 implementation that enables the application to automatically access **ALL** Google Sheets owned by or shared with a user, including new sheets created in the future, without requiring additional permissions after the first OAuth login.

## Key Features

✅ **Full Drive + Sheets Scopes** - Complete access to all user sheets  
✅ **Refresh Token Storage** - Secure storage and automatic refresh  
✅ **Auto-Access Any Sheet** - Access all current and future sheets automatically  
✅ **Token Auto-Refresh** - Automatic token refresh when expired  
✅ **Session Management** - Proper user session isolation  

## 1. OAuth2 Scopes

The application requests the following scopes:

```python
SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",  # Full access to all spreadsheets
    "https://www.googleapis.com/auth/drive",        # Full access to Google Drive (not just readonly)
    "https://www.googleapis.com/auth/userinfo.email",
    "https://www.googleapis.com/auth/userinfo.profile",
]
```

**Why these scopes?**
- `spreadsheets`: Full read/write access to all Google Sheets
- `drive`: Full access to Google Drive (allows listing and accessing all files)
- Together, these scopes grant access to ALL sheets owned by or shared with the user, including new ones

## 2. OAuth2 Flow Configuration

The OAuth2 flow is configured to ensure refresh tokens are obtained:

```python
authorization_url, _ = flow.authorization_url(
    access_type="offline",  # ✅ Request refresh token
    include_granted_scopes="true",
    prompt="consent",  # ✅ Force consent screen to get refresh token
    state=state,
)
```

**Key parameters:**
- `access_type="offline"`: Ensures a refresh token is returned
- `prompt="consent"`: Forces the consent screen, ensuring refresh token on first login

## 3. Refresh Token Storage

Refresh tokens are securely stored in the database:

```javascript
{
  "_id": "oauth_user@example.com",
  "user_email": "user@example.com",
  "user_name": "John Doe",
  "access_token": "...",           // Current access token
  "refresh_token": "...",           // ✅ Stored securely
  "token_uri": "https://oauth2.googleapis.com/token",
  "client_id": "...",
  "client_secret": "...",
  "scopes": [...],
  "expiry": "2025-01-15T12:00:00Z",
  "connected_at": "2025-01-15T10:00:00Z",
  "updated_at": "2025-01-15T10:00:00Z"
}
```

## 4. Automatic Token Refresh

The system automatically refreshes expired access tokens using the stored refresh token:

### Implementation

**In `GoogleDriveService.get_credentials()`:**
```python
# Automatically refresh if expired
if auto_refresh and creds.expired and creds.refresh_token:
    try:
        creds.refresh(Request())
        # Update token in database
        await db.oauth_tokens.update_one(
            {"user_email": user_email},
            {
                "$set": {
                    "access_token": creds.token,
                    "expiry": creds.expiry.isoformat(),
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                }
            },
        )
    except Exception as e:
        # Handle refresh failure
        logger.error(f"Failed to refresh token: {str(e)}")
        return None
```

**In `SheetProcessor._get_oauth_credentials()`:**
- Same automatic refresh logic
- Ensures credentials are always valid when accessing sheets

## 5. Auto-Access Any User Sheet

The application can automatically access any Google Sheet owned by or shared with the user:

### Google Drive Service

**New Service: `GoogleDriveService`**

Located in: `backend/app/services/google_drive_service.py`

**Key Methods:**

1. **`list_user_sheets()`** - List all user's Google Sheets
   ```python
   sheets = await drive_service.list_user_sheets(
       user_email="user@example.com",
       db=db,
       include_shared=True  # Include sheets shared with user
   )
   ```

2. **`get_sheet_by_id()`** - Get specific sheet metadata
   ```python
   sheet_info = await drive_service.get_sheet_by_id(
       sheet_id="1abc123...",
       user_email="user@example.com",
       db=db
   )
   ```

3. **`check_sheet_access()`** - Check if user has access
   ```python
   access_info = await drive_service.check_sheet_access(
       sheet_id="1abc123...",
       user_email="user@example.com",
       db=db
   )
   ```

### Automatic Sheet Access

When a user accesses a Google Sheet:

1. System checks for OAuth2 tokens for the user
2. Automatically refreshes expired tokens using refresh token
3. Uses OAuth2 credentials to access the sheet
4. **No additional permissions needed** - access is automatic

## 6. API Endpoints

### List User's Sheets

```http
GET /api/v1/oauth2/sheets/list?user_email=user@example.com
GET /api/v1/oauth2/sheets/list?conversation_id=chat_abc123
GET /api/v1/oauth2/sheets/list?session_id=session_xyz789
```

**Response:**
```json
{
  "user_email": "user@example.com",
  "sheets_count": 15,
  "sheets": [
    {
      "id": "1abc123...",
      "name": "My Spreadsheet",
      "url": "https://docs.google.com/spreadsheets/d/1abc123...",
      "created_time": "2025-01-10T10:00:00Z",
      "modified_time": "2025-01-15T12:00:00Z",
      "owners": [...],
      "shared": false,
      "web_view_link": "..."
    },
    ...
  ]
}
```

### Check Sheet Access

```http
GET /api/v1/oauth2/sheets/{sheet_id}/check?user_email=user@example.com
```

**Response:**
```json
{
  "has_access": true,
  "sheet_id": "1abc123...",
  "sheet_name": "My Spreadsheet",
  "url": "https://docs.google.com/spreadsheets/d/1abc123..."
}
```

## 7. Session Management

### Session Isolation

Each conversation is linked to:
- `session_id`: Unique session identifier
- `user_email`: User's email address
- `oauth_user_email`: Email associated with OAuth2 tokens

### Check OAuth2 Status

```http
GET /api/v1/oauth2/status?user_email=user@example.com
GET /api/v1/oauth2/status?conversation_id=chat_abc123
GET /api/v1/oauth2/status?session_id=session_xyz789
```

**Response:**
```json
{
  "connected": true,
  "user_email": "user@example.com",
  "user_name": "John Doe",
  "connected_at": "2025-01-15T10:00:00Z"
}
```

### Logout

```http
POST /api/v1/oauth2/revoke?user_email=user@example.com
POST /api/v1/oauth2/revoke?session_id=session_xyz789
```

**What happens:**
1. OAuth tokens revoked at Google
2. Tokens removed from database
3. OAuth links cleared from conversations
4. User logged out

## 8. How It Works - Complete Flow

### First-Time User

1. **User starts conversation**
   ```http
   POST /api/v1/chat/start?user_email=user@example.com
   ```
   - Creates conversation with `session_id` and `user_email`

2. **User grants OAuth2 access**
   ```http
   GET /api/v1/oauth2/authorize?conversation_id=chat_abc123
   ```
   - Redirects to Google OAuth2 consent screen
   - User grants permissions
   - **Refresh token is obtained and stored**

3. **OAuth2 callback**
   ```http
   GET /api/v1/oauth2/callback?code=...&state=...
   ```
   - Exchange authorization code for tokens
   - **Store refresh token in database**
   - Link OAuth to conversation

### Subsequent Access

1. **User accesses a Google Sheet**
   - System checks for OAuth tokens
   - **Automatically refreshes expired tokens** using refresh token
   - Uses OAuth credentials to access sheet
   - **No additional permissions needed**

2. **User creates a new sheet**
   - New sheet is automatically accessible
   - **No additional OAuth flow needed**
   - System can list and access it immediately

3. **User accesses any sheet**
   - System uses stored refresh token to get fresh access token
   - Accesses sheet using OAuth credentials
   - **Works for all sheets owned by or shared with user**

## 9. Security Considerations

### Refresh Token Security

- ✅ Refresh tokens stored securely in database
- ✅ Never exposed to frontend
- ✅ Automatically refreshed when expired
- ✅ Revoked on logout

### Session Security

- ✅ Each session has unique `session_id`
- ✅ Sessions isolated per user
- ✅ Cross-session access prevented
- ✅ Logout clears all session data

### Token Refresh

- ✅ Automatic refresh when expired
- ✅ Refresh failures handled gracefully
- ✅ Tokens updated in database after refresh
- ✅ Fallback to service account if OAuth fails

## 10. Testing

### Test OAuth2 Flow

1. Start a conversation:
   ```bash
   curl -X POST "http://localhost:8000/api/v1/chat/start?user_email=test@example.com"
   ```

2. Check OAuth2 status (should be `connected: false`):
   ```bash
   curl "http://localhost:8000/api/v1/oauth2/status?user_email=test@example.com"
   ```

3. Initiate OAuth2:
   ```bash
   curl "http://localhost:8000/api/v1/oauth2/authorize?conversation_id=chat_abc123"
   ```

4. After granting access, check status again (should be `connected: true`):
   ```bash
   curl "http://localhost:8000/api/v1/oauth2/status?user_email=test@example.com"
   ```

### Test Sheet Access

1. List user's sheets:
   ```bash
   curl "http://localhost:8000/api/v1/oauth2/sheets/list?user_email=test@example.com"
   ```

2. Check access to specific sheet:
   ```bash
   curl "http://localhost:8000/api/v1/oauth2/sheets/1abc123.../check?user_email=test@example.com"
   ```

3. Access sheet in chat:
   ```bash
   curl -X POST "http://localhost:8000/api/v1/chat/chat_abc123" \
     -H "Content-Type: application/json" \
     -d '{"message": "What columns are in this sheet?", "google_sheets_url": "https://docs.google.com/spreadsheets/d/1abc123..."}'
   ```

## 11. Troubleshooting

### Refresh Token Not Obtained

**Issue:** Refresh token not returned on first login

**Solution:**
- Ensure `access_type="offline"` is set
- Ensure `prompt="consent"` is set
- User must complete full consent flow

### Token Refresh Fails

**Issue:** Access token refresh fails

**Possible causes:**
- Refresh token revoked by user
- Refresh token expired (rare, but possible)
- Network issues

**Solution:**
- User needs to re-authenticate
- Check token validity in database
- Verify refresh token exists

### Cannot Access New Sheets

**Issue:** New sheets created by user are not accessible

**Possible causes:**
- OAuth scopes not granted
- Token refresh failed
- Sheet not owned by user

**Solution:**
- Verify OAuth scopes include `drive` and `spreadsheets`
- Check token refresh is working
- Verify user owns the sheet

## 12. Summary

✅ **OAuth2 with Drive + Sheets scopes** - Complete access to all sheets  
✅ **Refresh token storage** - Securely stored in database  
✅ **Automatic token refresh** - Expired tokens refreshed automatically  
✅ **Auto-access any sheet** - All current and future sheets accessible  
✅ **Session management** - Proper isolation and logout  
✅ **No additional permissions** - One-time OAuth grants permanent access  

The application now has complete access to all Google Sheets owned by or shared with authenticated users, including new sheets created in the future, without requiring additional OAuth flows.



