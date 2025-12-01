# OAuth2 Implementation for Google Sheets

## Overview

This document describes the OAuth2 implementation that allows users to connect their Google accounts to access their Google Sheets without requiring public sharing or service account permissions.

## Architecture

### Backend Components

1. **OAuth2 Service** (`app/services/oauth2_service.py`)
   - Handles OAuth2 authorization flow
   - Manages token exchange and refresh
   - Provides credential management

2. **OAuth2 Routes** (`app/api/routes/oauth2.py`)
   - `/api/v1/oauth2/authorize` - Initiates OAuth2 flow
   - `/api/v1/oauth2/callback` - Handles OAuth2 callback
   - `/api/v1/oauth2/status` - Checks connection status
   - `/api/v1/oauth2/revoke` - Revokes OAuth2 connection

3. **Updated Services**
   - `sheet_processor.py` - Uses OAuth2 tokens when available, falls back to service account
   - `code_executor.py` - Provides OAuth2 credentials to executed code via `get_sheets_service()`
   - `chat_engine.py` - Passes user email to services for OAuth2 token lookup

### Frontend Components

1. **OAuth2 API Functions** (`src/services/api.ts`)
   - `initiateOAuth2()` - Starts OAuth2 flow
   - `getOAuth2Status()` - Gets connection status
   - `revokeOAuth2()` - Disconnects Google account

2. **OAuth2 Callback Component** (`src/components/OAuth2Callback.tsx`)
   - Handles OAuth2 callback redirect
   - Shows success/error messages
   - Redirects to home page

3. **Chat Interface Updates** (`src/components/ChatInterface.tsx`)
   - Shows OAuth2 connection status
   - Provides connect/disconnect buttons

## Environment Variables

Add these to your `.env` file:

```env
# Google OAuth2 Credentials
GOOGLE_OAUTH2_CLIENT_ID=your-client-id.apps.googleusercontent.com
GOOGLE_OAUTH2_CLIENT_SECRET=your-client-secret
GOOGLE_OAUTH2_REDIRECT_URI=http://localhost:8000/api/v1/oauth2/callback

# Frontend URL (for OAuth2 callback redirect)
FRONTEND_URL=http://localhost:5173
```

For production, update `GOOGLE_OAUTH2_REDIRECT_URI` and `FRONTEND_URL` to your production URLs.

## Google Cloud Console Setup

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Select your project
3. Navigate to **APIs & Services** > **Credentials**
4. Click **Create Credentials** > **OAuth 2.0 Client ID**
5. Configure:
   - Application type: **Web application**
   - Authorized redirect URIs:
     - `http://localhost:8000/api/v1/oauth2/callback` (development)
     - `https://your-backend-url/api/v1/oauth2/callback` (production)
6. Copy the **Client ID** and **Client Secret** to your `.env` file

## OAuth2 Flow

1. **User clicks "Connect Google Account"**
   - Frontend calls `/api/v1/oauth2/authorize?conversation_id=...`
   - Backend generates authorization URL and redirects user

2. **User grants permissions**
   - Google shows consent screen
   - User grants access to Google Sheets

3. **OAuth2 Callback**
   - Google redirects to `/api/v1/oauth2/callback?code=...&state=...`
   - Backend exchanges code for tokens
   - Tokens stored in database with user email
   - Backend redirects to frontend with success/error

4. **Using OAuth2 Tokens**
   - When accessing sheets, system checks for OAuth2 tokens first
   - If available and valid, uses OAuth2 credentials
   - If expired, automatically refreshes using refresh token
   - Falls back to service account if OAuth2 not available

## Database Schema

### `oauth_tokens` Collection

```javascript
{
  "_id": "oauth_user@example.com",
  "user_email": "user@example.com",
  "user_name": "User Name",
  "user_id": "123456789",
  "access_token": "...",
  "refresh_token": "...",
  "token_uri": "https://oauth2.googleapis.com/token",
  "client_id": "...",
  "client_secret": "...",
  "scopes": ["https://www.googleapis.com/auth/spreadsheets", ...],
  "expiry": "2025-01-01T12:00:00Z",
  "connected_at": "2025-01-01T10:00:00Z",
  "updated_at": "2025-01-01T10:00:00Z"
}
```

### `oauth_states` Collection

Temporary storage for OAuth2 state parameter (CSRF protection):

```javascript
{
  "_id": "oauth_state_...",
  "state": "...",
  "conversation_id": "...",
  "created_at": "...",
  "expires_at": "..."
}
```

### `conversations` Collection Updates

Conversations can now have OAuth2 user association:

```javascript
{
  "_id": "conversation_id",
  "oauth_user_email": "user@example.com",
  "oauth_connected_at": "2025-01-01T10:00:00Z",
  // ... other fields
}
```

## Security Considerations

1. **Token Storage**: Tokens are stored in MongoDB. In production, consider encrypting sensitive fields.

2. **State Parameter**: Used for CSRF protection during OAuth2 flow.

3. **Token Refresh**: Access tokens are automatically refreshed when expired using refresh tokens.

4. **Scope Limitation**: Only requests necessary scopes:
   - `https://www.googleapis.com/auth/spreadsheets` - Full access to sheets
   - `https://www.googleapis.com/auth/drive.readonly` - Read-only access to Drive (for shared sheets)

5. **Fallback**: System falls back to service account if OAuth2 not available, maintaining backward compatibility.

## Usage

### For Users

1. Start a conversation
2. Click "Connect Google Account" button
3. Grant permissions in Google consent screen
4. Start using sheets - no need to share with service account!

### For Developers

The system automatically uses OAuth2 tokens when available:

```python
# In code_executor.py, get_sheets_service() automatically uses OAuth2 if available
service = get_sheets_service()  # Uses OAuth2 if user connected, otherwise service account
```

## Troubleshooting

### OAuth2 Not Working

1. Check environment variables are set correctly
2. Verify redirect URI matches Google Cloud Console configuration
3. Check browser console for errors
4. Verify OAuth2 consent screen is configured in Google Cloud Console

### Token Refresh Fails

1. Check refresh token is stored in database
2. Verify client ID and secret are correct
3. Check token hasn't been revoked by user

### Sheets Still Require Sharing

- OAuth2 allows access to user's own sheets
- For sheets owned by others, they still need to be shared with the user's Google account
- The user's OAuth2 token provides access to sheets they have permission to access

## Migration from Service Account

The system maintains backward compatibility:
- If OAuth2 tokens are available, they are used
- If not, falls back to service account
- Users can gradually migrate by connecting their Google accounts





