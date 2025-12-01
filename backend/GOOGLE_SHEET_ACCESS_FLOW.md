# Google Sheet Access Flow

## Overview

When a user provides a Google Sheet URL, the application now follows this workflow:

1. **FIRST**: Check if we have access to the sheet
2. **THEN**: 
   - If access is granted → Load and process the sheet
   - If access is NOT granted → Request access from the user (don't try to load)

## Implementation Details

### Access Check Flow

1. **When a new sheet URL is detected:**
   - The system immediately calls `check_sheet_access()` to verify permissions
   - If access is denied, the sheet identifier is stored but no loading attempt is made
   - The LLM is informed with detailed access instructions
   - The conversation is marked with `needs_access: True`

2. **When user indicates access is granted:**
   - The system checks access again using `check_and_notify_sheet_access()`
   - If access is confirmed, the sheet is loaded and processed
   - The `needs_access` flag is cleared

3. **When using an existing active sheet:**
   - If the sheet has `needs_access: True`, access is checked first
   - If previously working, the system attempts to load directly
   - If loading fails, access is re-checked

### Code Changes

**File: `backend/app/services/chat_engine.py`**

- Lines 149-218: New sheet URLs now check access FIRST before loading
- Lines 219-305: Active sheets with access issues are handled appropriately
- Access check results are stored in conversation metadata for tracking

**File: `backend/app/services/llm_engine.py`**

- Enhanced prompts to ensure LLM always requests access when needed
- Clear instructions provided when access is denied
- LLM is explicitly told NOT to proceed until access is granted

### User Experience

1. **User shares a sheet URL**
2. **System checks access immediately**
3. **If no access:**
   - User receives friendly instructions on how to share
   - System provides service account email if using service account auth
   - System waits for user confirmation
4. **If access granted:**
   - Sheet is loaded automatically
   - Conversation continues normally

### Access Request Messages

The LLM will provide messages like:

- "I need access to your Google Sheet first. Please share it with [service-account-email]..."
- "Once you've shared the sheet, let me know by saying 'I've shared it' and I'll check access..."
- "Great! I can now access your sheet. How can I help you with it?"

## Testing

To test the access flow:

1. Share a Google Sheet URL without granting access
2. Verify the system requests access before attempting operations
3. Grant access and inform the system
4. Verify the sheet is loaded and accessible

## Benefits

✅ **Prevents unnecessary API calls** - No attempt to load without access  
✅ **Clear user guidance** - Users know exactly what to do  
✅ **Better error handling** - Access issues are caught early  
✅ **Improved UX** - Users aren't confused by failed operations

