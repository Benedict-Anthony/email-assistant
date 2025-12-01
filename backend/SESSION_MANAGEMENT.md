# Session Management and OAuth2 Integration

## Overview

This document describes the session management and OAuth2 integration features that enable:
1. Automatic access to all Google Sheets after one-time OAuth2 authorization
2. Proper session isolation and user identification
3. Logout functionality
4. Automatic OAuth token detection and usage

## Features

### 1. Automatic Google Sheets Access

Once a user grants OAuth2 access, the application automatically has access to **ALL** Google Sheets associated with their account, including:
- Sheets they own
- Sheets shared with them
- New sheets created in the future

This is achieved through the OAuth2 scopes:
- `https://www.googleapis.com/auth/spreadsheets` - Full access to all spreadsheets
- `https://www.googleapis.com/auth/drive.readonly` - Read access to Google Drive

**How it works:**
- When a user grants access via OAuth2, tokens are stored in the database linked to their email
- When accessing any Google Sheet, the system automatically:
  1. Checks for OAuth2 tokens for the user
  2. Uses OAuth2 credentials if available (preferred)
  3. Falls back to service account if OAuth2 not available
  4. Automatically refreshes expired tokens

### 2. Session Management

#### Session Isolation

Each conversation is now linked to:
- `session_id`: Unique identifier for the user's session (generated automatically)
- `user_email`: User's email address (optional, can be set when creating conversation)
- `oauth_user_email`: Email associated with OAuth2 tokens (auto-linked)

**Session Isolation Rules:**
- Users can only access conversations with matching `session_id`
- Conversations are filtered by `session_id` when listing
- Cross-session access is prevented

#### Creating Conversations

```http
POST /api/v1/chat/start
```

**Query Parameters:**
- `user_email` (optional): User's email address
- `session_id` (optional): Session ID (auto-generated if not provided)

**Response:**
```json
{
  "conversation_id": "chat_abc123",
  "session_id": "session_xyz789",
  "title": "Chat abc123",
  "user_email": "user@example.com",
  "has_oauth": true
}
```

#### Listing Conversations

```http
GET /api/v1/chat/list?session_id=session_xyz789
```

**Query Parameters:**
- `session_id` (optional): Filter by session ID
- `user_email` (optional): Filter by user email
- `limit` (optional): Maximum number of conversations (default: 50)

**Response:**
```json
[
  {
    "conversation_id": "chat_abc123",
    "session_id": "session_xyz789",
    "user_email": "user@example.com",
    "created_at": "2025-01-15T10:00:00Z",
    "updated_at": "2025-01-15T10:05:00Z",
    "message_count": 5,
    "active_sheet": {...},
    "title": "Chat abc123",
    "has_oauth": true
  }
]
```

### 3. OAuth2 Status Detection

The system automatically detects OAuth2 status in multiple ways:

#### Check OAuth2 Status

```http
GET /api/v1/oauth2/status
```

**Query Parameters:**
- `conversation_id` (optional): Check status for a conversation
- `user_email` (optional): Check status for a user email
- `session_id` (optional): Check status for a session

**Response:**
```json
{
  "connected": true,
  "user_email": "user@example.com",
  "user_name": "John Doe",
  "connected_at": "2025-01-15T10:00:00Z"
}
```

**Auto-linking:**
- If a conversation has `user_email` but no `oauth_user_email`, the system automatically:
  1. Checks for OAuth tokens matching the `user_email`
  2. Links the OAuth tokens to the conversation
  3. Updates the conversation with `oauth_user_email`

### 4. Logout Functionality

#### Revoke OAuth2 and Logout

```http
POST /api/v1/oauth2/revoke
```

**Query Parameters:**
- `conversation_id` (optional): Revoke for a specific conversation
- `user_email` (optional): Revoke for a specific user
- `session_id` (optional): Revoke for all conversations in a session

**Response:**
```json
{
  "success": true,
  "message": "OAuth2 connection revoked and logged out",
  "user_email": "user@example.com"
}
```

**What happens:**
1. OAuth tokens are revoked at Google
2. Tokens are removed from the database
3. OAuth links are removed from conversations
4. User is logged out

### 5. Automatic OAuth Token Usage

The system automatically uses OAuth2 tokens when available:

1. **When loading Google Sheets:**
   - Checks conversation for `oauth_user_email`
   - If not found, checks `user_email` and looks up OAuth tokens
   - Auto-links OAuth tokens to conversation if found
   - Uses OAuth credentials to access sheets

2. **Token Refresh:**
   - Automatically refreshes expired tokens
   - Updates tokens in database after refresh
   - Falls back to service account if refresh fails

3. **Priority:**
   - OAuth2 credentials (if available) - **Preferred**
   - Service account credentials (fallback)

## Usage Examples

### Example 1: Start Conversation with User Email

```bash
# Start a conversation with user email
curl -X POST "http://localhost:8000/api/v1/chat/start?user_email=user@example.com"

# Response includes session_id for session management
```

### Example 2: Check OAuth2 Status

```bash
# Check status for a conversation
curl "http://localhost:8000/api/v1/oauth2/status?conversation_id=chat_abc123"

# Check status for a session
curl "http://localhost:8000/api/v1/oauth2/status?session_id=session_xyz789"

# Check status for a user
curl "http://localhost:8000/api/v1/oauth2/status?user_email=user@example.com"
```

### Example 3: List Conversations for Session

```bash
# List conversations for a specific session
curl "http://localhost:8000/api/v1/chat/list?session_id=session_xyz789"
```

### Example 4: Logout

```bash
# Logout for a session (revokes OAuth for all conversations in session)
curl -X POST "http://localhost:8000/api/v1/oauth2/revoke?session_id=session_xyz789"

# Logout for a specific user
curl -X POST "http://localhost:8000/api/v1/oauth2/revoke?user_email=user@example.com"
```

### Example 5: Chat with Session Isolation

```bash
# Send a message (session_id is verified)
curl -X POST "http://localhost:8000/api/v1/chat/chat_abc123" \
  -H "Content-Type: application/json" \
  -d '{"message": "What columns are in my sheet?"}' \
  -G --data-urlencode "session_id=session_xyz789"
```

## Frontend Integration

### Recommended Frontend Implementation

1. **Session Management:**
   - Generate a `session_id` when the user first visits (store in localStorage/sessionStorage)
   - Include `session_id` in all API requests
   - Use `session_id` to filter conversations

2. **User Email:**
   - Optionally collect user email when starting a conversation
   - Pass `user_email` when creating conversations
   - System will auto-link OAuth tokens if available

3. **OAuth2 Flow:**
   - Check OAuth2 status on page load
   - Show "Connect Google" button if not connected
   - After OAuth2 callback, check status again
   - System automatically uses OAuth tokens for all sheet operations

4. **Logout:**
   - Call `/oauth2/revoke?session_id=<session_id>` on logout
   - Clear session storage
   - Redirect to login/home page

## Security Considerations

1. **Session Isolation:**
   - Always verify `session_id` matches conversation's `session_id`
   - Prevent cross-session access
   - Filter conversations by `session_id`

2. **OAuth Token Security:**
   - Tokens are stored securely in database
   - Tokens are automatically refreshed when expired
   - Tokens are revoked on logout

3. **User Identification:**
   - Use `session_id` for session isolation
   - Use `user_email` for OAuth token lookup
   - Never expose sensitive token data to frontend

## Database Schema Updates

### Conversations Collection

```javascript
{
  "_id": "chat_abc123",
  "type": "chat",
  "session_id": "session_xyz789",        // NEW: Session isolation
  "user_email": "user@example.com",     // NEW: User email
  "oauth_user_email": "user@example.com", // OAuth email (auto-linked)
  "oauth_connected_at": "2025-01-15T10:00:00Z",
  "created_at": "2025-01-15T10:00:00Z",
  "updated_at": "2025-01-15T10:05:00Z",
  "messages": [],
  "active_sheet": {...},
  "sheet_history": [],
  "title": "Chat abc123"
}
```

## Migration Notes

For existing conversations:
- `session_id` will be `null` (can be set manually if needed)
- `user_email` will be `null` (can be set manually if needed)
- OAuth tokens can still be linked via `oauth_user_email`

To migrate existing conversations:
1. Generate `session_id` for each conversation
2. Optionally set `user_email` if known
3. System will auto-link OAuth tokens if `user_email` matches OAuth token email



