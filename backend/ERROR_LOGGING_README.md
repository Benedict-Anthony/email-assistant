# Google Sheets Access Error Logging

## Overview

When you try to grant access to Google Sheets and encounter errors, the system automatically logs all error details to a README file for easy tracking and debugging.

## Error Log File Location

**File**: `backend/GOOGLE_SHEETS_ACCESS_ERRORS.md`

This file is automatically created and updated whenever an error occurs during the access granting process.

## When Errors Are Logged

Errors are logged in the following scenarios:

1. **Initial Sheet Access Failure**
   - When a Google Sheet URL is provided but access fails
   - Error type: `sheet_access_error`

2. **Access Check Failure**
   - When the system fails to check access status
   - Error type: `sheet_access_check_failed`

3. **Access Granted But Loading Failed**
   - When access check passes but sheet loading fails
   - Error type: `sheet_load_after_access`

4. **Manual Access Check Failure**
   - When using the `/chat/{conversation_id}/check-sheet-access` endpoint
   - Error type: `manual_access_check_failed` or `access_check_failed`

5. **Access Check Exceptions**
   - When exceptions occur during access checking
   - Error type: `access_check_exception`

## What Gets Logged

Each error entry includes:

- **Timestamp**: When the error occurred
- **Error Type**: Category of the error
- **Error Message**: Detailed error description
- **Sheet Information**:
  - Sheet ID
  - Conversation ID
  - User Email (if available)
- **Access Information**:
  - Has Access status
  - Access Error Type
  - Service Account Email
  - Instructions provided to user
- **Full Error Response**: Complete JSON response with all details
- **Environment Information**:
  - GOOGLE_APPLICATION_CREDENTIALS path
  - GOOGLE_CLOUD_PROJECT
  - Timestamp

## Example Error Entry

```markdown
---

## Error Log Entry - 2025-01-15T10:30:45.123456+00:00

### Error Type
sheet_access_error

### Error Message
```
Permission denied. Please ensure:
1. The sheet is shared with your service account email
2. The service account has 'Viewer' permission or higher
3. The Google Sheets API is enabled in your GCP project

Service account email: service-account@project.iam.gserviceaccount.com
Share the sheet with this email address and grant at least 'Viewer' permission.
```

### Sheet Information
- **Sheet ID**: 1abc123def456
- **Conversation ID**: chat_7b813d3346d5
- **User Email**: user@example.com

### Access Information
- **Has Access**: False
- **Access Error Type**: permission_denied
- **Service Account Email**: service-account@project.iam.gserviceaccount.com
- **Instructions Provided**: Please share the Google Sheet with this email address: service-account@project.iam.gserviceaccount.com...

### Full Error Response
```json
{
  "error_type": "sheet_access_error",
  "error_message": "Permission denied...",
  "sheet_id": "1abc123def456",
  "access_info": {
    "has_access": false,
    "error_type": "permission_denied",
    "service_account_email": "service-account@project.iam.gserviceaccount.com"
  },
  "sheet_identifier": "https://docs.google.com/spreadsheets/d/1abc123def456"
}
```

### Environment Information
- **GOOGLE_APPLICATION_CREDENTIALS**: C:\path\to\credentials.json
- **GOOGLE_CLOUD_PROJECT**: your-project-id
- **Timestamp**: 2025-01-15T10:30:45.123456+00:00

---
```

## How to Use This for Debugging

1. **Check the Error Log File**
   - Open `backend/GOOGLE_SHEETS_ACCESS_ERRORS.md`
   - Look for the most recent error entries

2. **Identify the Error Type**
   - Check the "Error Type" section to understand what went wrong
   - Common types:
     - `permission_denied`: Sheet not shared with service account
     - `not_found`: Sheet ID/URL is invalid
     - `oauth_required`: OAuth2 authentication needed
     - `sheet_load_after_access`: Access granted but loading failed

3. **Review Access Information**
   - Check the service account email
   - Verify the sheet is shared with that email
   - Check the permissions granted (should be Viewer or Editor)

4. **Check Environment Variables**
   - Verify `GOOGLE_APPLICATION_CREDENTIALS` is set correctly
   - Verify `GOOGLE_CLOUD_PROJECT` is set correctly
   - Ensure the credentials file exists and is valid

5. **Review Full Error Response**
   - The JSON response contains all details
   - Use this to understand the exact issue

## Troubleshooting Common Errors

### Permission Denied
- **Solution**: Share the Google Sheet with the service account email shown in the error log
- **Steps**:
  1. Open your Google Sheet
  2. Click "Share" button
  3. Add the service account email from the error log
  4. Grant "Viewer" or "Editor" permission
  5. Try accessing again

### Sheet Not Found
- **Solution**: Verify the sheet URL/ID is correct
- **Check**: The sheet ID in the error log matches your actual sheet

### OAuth2 Required
- **Solution**: Connect your Google account via OAuth2
- **Steps**: Use the OAuth2 flow to authenticate

### Access Check Failed
- **Solution**: Check network connectivity and API status
- **Verify**: Google Sheets API is enabled in your GCP project

## File Management

- **Auto-created**: The file is automatically created on first error
- **Auto-updated**: New errors are appended to the file
- **Manual editing**: You can manually review/edit, but it will be overwritten on next error
- **Backup**: Consider backing up the file periodically for historical tracking

## Integration Points

Errors are logged from:
- `ChatEngine.process_message()` - When initial sheet access fails
- `ChatEngine.check_and_notify_sheet_access()` - When checking access status
- `POST /api/v1/chat/{conversation_id}/check-sheet-access` - When manually checking access

All errors are also logged to the database (`admin_errors` collection) for programmatic access.

## Next Steps

1. Try granting access to your Google Sheet
2. If errors occur, check `backend/GOOGLE_SHEETS_ACCESS_ERRORS.md`
3. Review the error details
4. Follow the troubleshooting steps
5. Try again after fixing the issue

The error log will help you track patterns and identify recurring issues.




