# Service Account Email Guarantee

## Overview

This document ensures that the LLM always has access to a valid service account email address when requesting Google Sheet access from users.

## Implementation

### 1. Always Retrieve Service Account Email

The service account email is now **always retrieved** when checking sheet access, regardless of authentication method:

**File: `backend/app/services/sheet_processor.py`**
- Line 470: Always calls `self._get_service_account_email()` regardless of OAuth2 usage
- This ensures the email is available even when OAuth2 is being used

### 2. LLM Prompt Enhancement

The LLM prompt explicitly includes the service account email and instructs it to **always provide it to the user**:

**File: `backend/app/services/llm_engine.py`**
- Lines 407-433: Enhanced prompt with explicit instructions to provide the email
- Uses bold formatting to emphasize the email address
- Includes step-by-step instructions with the email embedded

### 3. Error Handling

Service account email is retrieved even in error cases:

- When access check fails
- When API errors occur
- When unknown errors occur
- Always included in the response to ensure LLM has access

## Flow

1. **User shares Google Sheet URL**
   - System calls `check_sheet_access()`

2. **Access check retrieves service account email**
   - Always attempts to get email from credentials file
   - Email is included in access check response

3. **If access denied:**
   - `sheet_access_info` contains `service_account_email`
   - This is passed to the LLM prompt

4. **LLM receives explicit instructions:**
   - **CRITICAL: You MUST provide the user with this service account email address: [email]**
   - Step-by-step instructions include the email
   - LLM is told to explicitly mention the email to the user

5. **User receives clear instructions:**
   - "Please share the sheet with: **your-service-account@project.iam.gserviceaccount.com**"
   - Step-by-step instructions with email embedded
   - Clear call-to-action

## Service Account Email Retrieval

The email is extracted from the service account JSON file:

```python
def _get_service_account_email(self) -> Optional[str]:
    """Extract service account email from credentials JSON file"""
    if not self.google_credentials_path:
        return None
    try:
        with open(self.google_credentials_path, "r") as f:
            creds_data = json.load(f)
            return creds_data.get("client_email")
    except Exception:
        return None
```

**Location:** `backend/app/services/sheet_processor.py`, line 31

## LLM Prompt Structure

When access is denied, the LLM receives:

```
=== CRITICAL: GOOGLE SHEET ACCESS REQUIRED ===
The user provided a Google Sheet, but we don't have access to it yet.

**CRITICAL: You MUST provide the user with this service account email address:** [email]

The user needs to share the Google Sheet with: **[email]**

You MUST provide clear, friendly, step-by-step instructions:
1. Open the Google Sheet
2. Click the 'Share' button (top right corner)
3. In the 'Add people and groups' field, enter: **[email]**
4. Select 'Viewer' or 'Editor' from the permissions dropdown
5. Click 'Send' or 'Share'
6. Once shared, let me know by saying 'I've shared it' or 'try again'

**IMPORTANT: You MUST explicitly tell the user to share the sheet with this email:** [email]
```

## Fallback Handling

If the service account email cannot be retrieved:

1. The LLM is informed that the email is not available
2. Alternative instructions are provided (OAuth2 connection)
3. User is directed to contact support if needed

## Testing

To verify the email is always provided:

1. Share a Google Sheet without granting access
2. Check the LLM response - it should include the service account email
3. Verify the email format is valid (ends with `.iam.gserviceaccount.com`)
4. Confirm instructions are clear and actionable

## Summary

✅ **Service account email is always retrieved** when credentials file exists  
✅ **LLM prompt explicitly includes the email** with bold formatting  
✅ **Instructions embed the email** in every step  
✅ **Error cases handle email gracefully** with fallback instructions  
✅ **User receives clear, actionable guidance** with the email address

The system now guarantees that users always receive the service account email address needed to grant access to their Google Sheets.

