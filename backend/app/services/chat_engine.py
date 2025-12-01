"""Chat engine for processing user messages with LLM and sheet operations."""

import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.services.code_executor import CodeExecutor
from app.services.llm_engine import GeminiClient
from app.services.sheet_processor import SheetProcessor


SHEET_URL_PATTERN = re.compile(
    r"(https?://(?:docs|drive)\.google\.com/(?:spreadsheets|drive)/d/[a-zA-Z0-9-_]+)",
    re.IGNORECASE,
)


class ChatEngine:
    def __init__(self):
        self.llm = GeminiClient()
        self.sheet_processor = SheetProcessor()
        self.code_executor = CodeExecutor()

    async def process_message(
        self,
        conversation_id: str,
        message: str,
        file_data: Optional[Any] = None,
        file_type: Optional[str] = None,
        db=None,
        conversation: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Process a chat message with optional Google Sheets URL.
        Returns response with clarification, code preview, or execution results.
        """
        conversation = conversation or await db.conversations.find_one(
            {"_id": conversation_id}
        )

        # Check if user is indicating they've granted access
        access_granted_keywords = [
            "i've shared it",
            "i shared it",
            "i've granted access",
            "i granted access",
            "access granted",
            "try again",
            "try now",
            "check again",
            "i've given access",
            "shared",
            "done sharing",
        ]
        user_indicated_access = any(
            keyword in message.lower() for keyword in access_granted_keywords
        )

        # Detect Google Sheet URL from message at ANY point in the conversation
        # This allows users to paste a sheet URL at any time, not just at the start
        sheet_identifier = None
        if file_data and file_type == "google_sheets":
            sheet_identifier = str(file_data).strip()
        else:
            # Check message for inline Google Sheets URL (can be pasted at any point)
            inline_match = self._detect_sheet_url(message)
            if inline_match:
                sheet_identifier = inline_match
                # If URL detected in message, prioritize it (user might be switching sheets)
                print(f"Detected Google Sheet URL in message: {inline_match[:50]}...")

        sheet_reference_meta = None
        if sheet_identifier:
            sheet_reference_meta = {
                "source": "payload" if file_type == "google_sheets" else "message",
                "value": sheet_identifier,
            }

        # Save user message to database
        user_msg_id = f"msg_{int(datetime.now(timezone.utc).timestamp() * 1000)}"
        user_msg = {
            "_id": user_msg_id,
            "conversation_id": conversation_id,
            "sender": "user",
            "message": message,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "file_type": file_type,
            "has_file": file_data is not None,
        }
        if sheet_reference_meta:
            user_msg["sheet_reference"] = sheet_reference_meta
        await db.messages.insert_one(user_msg)

        # Update conversation timestamp
        await db.conversations.update_one(
            {"_id": conversation_id},
            {"$set": {"updated_at": datetime.now(timezone.utc).isoformat()}},
        )

        # Load conversation history (excluding the message we just added)
        history = [
            m
            async for m in db.messages.find({"conversation_id": conversation_id}).sort(
                "timestamp", 1
            )
            if m.get("_id") != user_msg_id
        ]

        # Process Google Sheets URL if provided or previously stored
        # ALWAYS try to load sheet from active_sheet if no new URL provided
        sheet_data = None
        sheet_context = None
        sheet_error_response = None
        sheet_access_info = None  # Initialize access info to avoid UnboundLocalError

        # Helper function to get user email with OAuth2 auto-linking
        async def get_user_email_with_oauth():
            user_email = None
            if conversation and db is not None:
                user_email = conversation.get("oauth_user_email")
            # If no oauth_user_email but user_email exists, check for OAuth tokens
            if not user_email and conversation.get("user_email"):
                oauth_token = await db.oauth_tokens.find_one(
                    {"user_email": conversation.get("user_email")}
                )
                if oauth_token:
                    user_email = oauth_token.get("user_email")
                    # Auto-link OAuth to conversation
                    await db.conversations.update_one(
                        {"_id": conversation_id},
                        {
                            "$set": {
                                "oauth_user_email": user_email,
                                "oauth_connected_at": oauth_token.get("connected_at"),
                            }
                        },
                    )
            return user_email

        # Helper function to load sheet with error handling
        async def load_sheet_safely(sheet_id_or_url):
            try:
                user_email = await get_user_email_with_oauth()
                loaded_data = await self.sheet_processor.load_google_sheets(
                    sheet_id_or_url, user_email=user_email, db=db
                )
                return loaded_data, None
            except RuntimeError as e:
                return None, str(e)

        # Priority 1: Load sheet from new URL if provided
        if sheet_identifier:
            # FIRST: Check if we have access to the sheet before attempting to load
            user_email = await get_user_email_with_oauth()
            access_check = await self.sheet_processor.check_sheet_access(
                sheet_identifier, user_email=user_email, db=db
            )

            if not access_check.get("has_access"):
                # No access - store the sheet identifier but don't load
                # The LLM will be informed and will request access
                sheet_error_response = (
                    access_check.get("instructions")
                    or access_check.get("error_message")
                    or "Access to the Google Sheet is required."
                )
                sheet_access_info = access_check
                # Store the sheet identifier in conversation for later access checks
                await db.conversations.update_one(
                    {"_id": conversation_id},
                    {
                        "$set": {
                            "active_sheet": {
                                "sheet_id": access_check.get("sheet_id"),
                                "url": sheet_identifier,
                                "needs_access": True,
                                "access_check": {
                                    "has_access": False,
                                    "error_type": access_check.get("error_type"),
                                    "service_account_email": access_check.get(
                                        "service_account_email"
                                    ),
                                    "instructions": access_check.get("instructions"),
                                },
                            }
                        }
                    },
                )
            else:
                # Access confirmed - proceed with loading the sheet
                sheet_data, error = await load_sheet_safely(sheet_identifier)
                if sheet_data:
                    sheet_context = await self._persist_sheet_context(
                        conversation_id=conversation_id,
                        db=db,
                        sheet_identifier=sheet_identifier,
                        sheet_data=sheet_data,
                    )
                    await db.messages.update_one(
                        {"_id": user_msg_id},
                        {
                            "$set": {
                                "sheet_reference.sheet_id": sheet_context.get(
                                    "sheet_id"
                                ),
                                "sheet_reference.sheet_title": sheet_context.get(
                                    "title"
                                ),
                            }
                        },
                    )
                    # Update conversation title with sheet name
                    if sheet_context.get("title"):
                        await db.conversations.update_one(
                            {"_id": conversation_id},
                            {"$set": {"title": sheet_context.get("title")}},
                        )
                    # Clear any previous access issues
                    await db.conversations.update_one(
                        {"_id": conversation_id},
                        {
                            "$unset": {
                                "active_sheet.needs_access": "",
                                "active_sheet.access_check": "",
                            }
                        },
                    )
                else:
                    # Access check passed but loading failed - this is unexpected
                    sheet_error_response = error
        # Priority 2: Load sheet from active_sheet if no new URL provided
        elif conversation and conversation.get("active_sheet"):
            active_sheet = conversation.get("active_sheet")
            # Check if this sheet previously had access issues
            if active_sheet.get("needs_access"):
                # First check if access has been granted now
                fallback_identifier = active_sheet.get("sheet_id") or active_sheet.get(
                    "url"
                )
                if fallback_identifier:
                    user_email = await get_user_email_with_oauth()
                    access_check = await self.sheet_processor.check_sheet_access(
                        fallback_identifier, user_email=user_email, db=db
                    )
                    if not access_check.get("has_access"):
                        # Still no access - inform the LLM
                        sheet_error_response = (
                            access_check.get("instructions")
                            or "Access to the Google Sheet is still required."
                        )
                        sheet_access_info = access_check
                        # Update access check info
                        await db.conversations.update_one(
                            {"_id": conversation_id},
                            {
                                "$set": {
                                    "active_sheet.needs_access": True,
                                    "active_sheet.access_check": {
                                        "has_access": False,
                                        "error_type": access_check.get("error_type"),
                                        "service_account_email": access_check.get(
                                            "service_account_email"
                                        ),
                                        "instructions": access_check.get(
                                            "instructions"
                                        ),
                                    },
                                }
                            },
                        )
                        sheet_context = active_sheet
                    else:
                        # Access granted! Clear the flag and load the sheet
                        sheet_data, error = await load_sheet_safely(fallback_identifier)
                        if sheet_data:
                            sheet_context = await self._persist_sheet_context(
                                conversation_id=conversation_id,
                                db=db,
                                sheet_identifier=fallback_identifier,
                                sheet_data=sheet_data,
                            )
                            # Update conversation title with sheet name
                            if sheet_context.get("title"):
                                await db.conversations.update_one(
                                    {"_id": conversation_id},
                                    {"$set": {"title": sheet_context.get("title")}},
                                )
                            # Clear access issues
                            await db.conversations.update_one(
                                {"_id": conversation_id},
                                {
                                    "$unset": {
                                        "active_sheet.needs_access": "",
                                        "active_sheet.access_check": "",
                                    }
                                },
                            )
                        else:
                            sheet_error_response = error
                            sheet_context = active_sheet
                else:
                    sheet_context = active_sheet
            else:
                # Sheet was previously loaded successfully, try loading again
                fallback_identifier = active_sheet.get("sheet_id") or active_sheet.get(
                    "url"
                )
                if fallback_identifier:
                    sheet_data, error = await load_sheet_safely(fallback_identifier)
                    if sheet_data:
                        sheet_context = await self._persist_sheet_context(
                            conversation_id=conversation_id,
                            db=db,
                            sheet_identifier=fallback_identifier,
                            sheet_data=sheet_data,
                        )
                        # Update conversation title with sheet name/title
                        if sheet_context.get("title"):
                            await db.conversations.update_one(
                                {"_id": conversation_id},
                                {"$set": {"title": sheet_context.get("title")}},
                            )
                    else:
                        # Check access in case it was revoked
                        user_email = await get_user_email_with_oauth()
                        access_check = await self.sheet_processor.check_sheet_access(
                            fallback_identifier, user_email=user_email, db=db
                        )
                        if not access_check.get("has_access"):
                            sheet_error_response = (
                                access_check.get("instructions")
                                or "Access to the Google Sheet may have been revoked."
                            )
                            sheet_access_info = access_check
                        else:
                            sheet_error_response = error
                        # But still try to use the stored context
                        sheet_context = active_sheet
                else:
                    sheet_context = active_sheet

        # If user indicated they've granted access, check it immediately
        if user_indicated_access and conversation:
            active_sheet = conversation.get("active_sheet")
            if active_sheet:
                check_sheet_id = active_sheet.get("url") or active_sheet.get("sheet_id")
                if check_sheet_id:
                    # Check access status
                    access_result = await self.check_and_notify_sheet_access(
                        conversation_id=conversation_id,
                        sheet_identifier=check_sheet_id,
                        db=db,
                        conversation=conversation,
                    )
                    if access_result.get("has_access"):
                        # Access granted! Update sheet_data and continue
                        sheet_data = access_result.get("sheet_data")
                        
                        # If sheet_data is available, persist it and update conversation title
                        if sheet_data:
                            sheet_context = await self._persist_sheet_context(
                                conversation_id=conversation_id,
                                db=db,
                                sheet_identifier=check_sheet_id,
                                sheet_data=sheet_data,
                            )
                            # Update conversation title with sheet name
                            if sheet_context.get("title"):
                                await db.conversations.update_one(
                                    {"_id": conversation_id},
                                    {"$set": {"title": sheet_context.get("title")}},
                                )
                        
                        sheet_error_response = None
                        # Create a friendly acknowledgment
                        ack_message = access_result.get(
                            "message", "Great! I can now access your sheet."
                        )
                        # This will be processed by the LLM below

        # If sheet loading failed, we already checked access above
        # Only check access here if sheet_error_response exists but sheet_access_info wasn't set
        # (This handles edge cases where error occurred during loading after access check passed)
        if sheet_error_response and not sheet_access_info:
            # This shouldn't normally happen since we check access first, but handle it anyway
            try:
                user_email = await get_user_email_with_oauth()
                if sheet_identifier:
                    sheet_access_info = await self.sheet_processor.check_sheet_access(
                        sheet_identifier, user_email=user_email, db=db
                    )

                # Log error to admin logs
                await self._log_admin_error(
                    db=db,
                    conversation_id=conversation_id,
                    error_type="sheet_access_error",
                    error_message=sheet_error_response,
                    sheet_id=sheet_access_info.get("sheet_id"),
                    access_info=sheet_access_info,
                    user_email=user_email,
                )

                # Log error to README file for tracking
                self._log_error_to_readme(
                    error_type="sheet_access_error",
                    error_message=sheet_error_response,
                    sheet_id=sheet_access_info.get("sheet_id"),
                    access_info=sheet_access_info,
                    user_email=user_email,
                    conversation_id=conversation_id,
                    full_error_response={
                        "error_type": "sheet_access_error",
                        "error_message": sheet_error_response,
                        "sheet_id": sheet_access_info.get("sheet_id"),
                        "access_info": sheet_access_info,
                        "sheet_identifier": sheet_identifier,
                    },
                )
            except Exception as e:
                # If access check fails, still log the original error
                error_msg = f"Failed to check access: {str(e)}"
                await self._log_admin_error(
                    db=db,
                    conversation_id=conversation_id,
                    error_type="sheet_access_check_failed",
                    error_message=error_msg,
                    sheet_id=sheet_identifier,
                    access_info=None,
                    user_email=(
                        conversation.get("oauth_user_email") if conversation else None
                    ),
                )

                # Log to README
                self._log_error_to_readme(
                    error_type="sheet_access_check_failed",
                    error_message=error_msg,
                    sheet_id=sheet_identifier,
                    access_info=None,
                    user_email=(
                        conversation.get("oauth_user_email") if conversation else None
                    ),
                    conversation_id=conversation_id,
                    full_error_response={
                        "error_type": "sheet_access_check_failed",
                        "error_message": error_msg,
                        "original_error": sheet_error_response,
                        "sheet_identifier": sheet_identifier,
                    },
                )

            # Store the error in sheet_data as None, but add access info for the LLM
            sheet_data = None
            # Note: We continue processing - the LLM will handle prompting the user appropriately

        # If user indicated access was granted and we successfully loaded the sheet,
        # modify the message context for the LLM
        llm_message = message
        if user_indicated_access and sheet_data and not sheet_error_response:
            # Add context that access was just granted
            llm_message = (
                f"{message}\n\n[Note: The user just granted access to the Google Sheet, "
                "and I can now access it successfully. Acknowledge this positively and "
                "let them know I'm ready to help with their sheet.]"
            )

        # ALWAYS pass sheet_data to LLM if we have it (from active_sheet or new URL)
        # This ensures the LLM always knows about the sheet throughout the conversation
        if not sheet_data and conversation and conversation.get("active_sheet"):
            # Try to load from active_sheet one more time if we don't have sheet_data
            fallback_identifier = conversation["active_sheet"].get(
                "sheet_id"
            ) or conversation["active_sheet"].get("url")
            if fallback_identifier:
                sheet_data, error = await load_sheet_safely(fallback_identifier)
                if sheet_data:
                    sheet_context = await self._persist_sheet_context(
                        conversation_id=conversation_id,
                        db=db,
                        sheet_identifier=fallback_identifier,
                        sheet_data=sheet_data,
                    )
                else:
                    # If we can't load, use the stored context at least
                    sheet_context = conversation.get("active_sheet")
                    # Create minimal sheet_data from context for LLM so it knows about the sheet
                    if sheet_context:
                        sheet_data = {
                            "sheet_id": sheet_context.get("sheet_id"),
                            "title": sheet_context.get("title"),
                            "type": "google_sheets",
                        }

        # Get LLM response (include access info if available)
        # ALWAYS pass sheet_data if we have any sheet context - this ensures LLM remembers the sheet
        llm_response = await self.llm.chat_with_sheet(
            message=llm_message,
            history=history[-10:],  # Last 10 messages for context
            sheet_data=sheet_data,  # Always pass if available
            sheet_access_info=sheet_access_info,  # Pass access info to LLM
        )

        action = llm_response.get("action", "respond")
        assistant_message = llm_response.get("response", "")

        def _sanitize_text(message_text: str) -> str:
            if not message_text:
                return ""
            cleaned = message_text.replace("**", "")
            cleaned = cleaned.replace("__", "")
            cleaned = cleaned.replace("*", "")
            cleaned = cleaned.replace("`", "")
            cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
            return cleaned.strip()

        def _filter_technical_errors(text: str) -> str:
            """
            Filter out technical error messages that shouldn't be shown to users.
            Returns cleaned text with technical errors removed.
            """
            if not text:
                return ""

            lines = text.split("\n")
            filtered_lines = []

            # Technical error patterns to filter out
            technical_error_patterns = [
                "GOOGLE_APPLICATION_CREDENTIALS",
                "environment variable not set",
                "Error:",
                "Exception:",
                "Traceback (most recent call last):",
                'File "<string>"',
                "ImportError:",
                "ModuleNotFoundError:",
                "NameError:",
                "AttributeError:",
                "TypeError:",
                "ValueError:",
                "KeyError:",
            ]

            skip_next_lines = 0
            for line in lines:
                # Skip lines that are part of a traceback
                if skip_next_lines > 0:
                    skip_next_lines -= 1
                    continue

                # Check if this line contains a technical error
                is_technical = any(
                    pattern in line for pattern in technical_error_patterns
                )

                if is_technical:
                    # Skip this line and potentially the next few (for tracebacks)
                    if "Traceback" in line or "Exception:" in line or "Error:" in line:
                        skip_next_lines = 5  # Skip traceback lines
                    continue

                # Keep non-technical lines
                filtered_lines.append(line)

            filtered_text = "\n".join(filtered_lines).strip()

            # If we filtered everything, return empty string
            if not filtered_text:
                return ""

            return filtered_text

        # Check if LLM needs clarification
        if action == "clarify" or llm_response.get("needs_clarification"):
            clarification_message = (
                llm_response.get("clarification_question") or assistant_message
            )
            clarification_message = _sanitize_text(clarification_message.strip())
            response_msg = {
                "_id": f"msg_{int(datetime.now(timezone.utc).timestamp() * 1000)}",
                "conversation_id": conversation_id,
                "sender": "assistant",
                "message": clarification_message,
                "needs_clarification": True,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "action": "clarify",
                "status": "needs_clarification",
            }
            await db.messages.insert_one(response_msg)
            await self._record_usage(
                db=db,
                conversation_id=conversation_id,
                user_message_id=user_msg_id,
                assistant_message=response_msg,
                llm_payload=llm_response,
                execution_result=None,
                sheet_context=sheet_context,
                user_message_text=message,
            )
            return {
                "conversation_id": conversation_id,
                "message": clarification_message,
                "needs_clarification": True,
                "clarification_question": llm_response.get("clarification_question"),
                "action": "clarify",
                "status": "needs_clarification",
            }

        # Generate code preview if LLM suggests execution
        if llm_response.get("suggest_execution"):
            code = llm_response.get("generated_code", "")
            if code:
                # Try execution with automatic retry
                max_retries = 2
                execution_result = None
                last_error = None
                retry_count = 0

                # Get user email from conversation for OAuth2
                user_email = None
                if conversation and db is not None:
                    user_email = conversation.get("oauth_user_email")

                for attempt in range(max_retries + 1):
                    execution_result = await self.code_executor.execute_code(
                        code=code,
                        sheet_data=sheet_data,
                        safe_mode=True,
                        user_email=user_email,
                        db=db,
                    )

                    if execution_result.get("success"):
                        break

                    last_error = execution_result.get("error", "Unknown error occurred")

                    # Detect specific error types for better handling
                    error_type = None
                    if not sheet_data or (
                        sheet_data and not sheet_data.get("sheet_id")
                    ):
                        error_type = "sheet_data_unavailable"
                    elif (
                        "sheet_data" in last_error.lower()
                        or "spreadsheet_id" in last_error.lower()
                        or "not available" in last_error.lower()
                        or "Cannot set up" in last_error
                    ):
                        error_type = "sheet_data_unavailable"
                    elif (
                        "network" in last_error.lower()
                        or "connection" in last_error.lower()
                        or "http" in last_error.lower()
                    ):
                        error_type = "network_error"
                    elif "timeout" in last_error.lower():
                        error_type = "timeout_error"
                    elif (
                        "permission" in last_error.lower()
                        or "403" in last_error.lower()
                    ):
                        error_type = "permission_error"
                    elif (
                        "not found" in last_error.lower() or "404" in last_error.lower()
                    ):
                        error_type = "not_found_error"

                    # If this isn't the last attempt, ask LLM to fix the code
                    if attempt < max_retries:
                        retry_count += 1
                        # Get updated history including the error
                        updated_history = [
                            m
                            async for m in db.messages.find(
                                {"conversation_id": conversation_id}
                            ).sort("timestamp", 1)
                        ]

                        # Ask LLM to fix the code based on the error with more context
                        # Provide helpful context about available variables and functions
                        context_info = ""
                        error_guidance = ""

                        if error_type == "sheet_data_unavailable":
                            error_guidance = (
                                "\n\nERROR CONTEXT: The sheet_data is not available. "
                                "This could mean:\n"
                                "- The sheet hasn't been loaded yet\n"
                                "- There was an issue loading the sheet\n"
                                "- Network or authentication problems\n\n"
                                "IMPORTANT: Do NOT ask the user to clarify or provide technical details. "
                                "Instead, respond naturally like: 'I'm having trouble accessing your sheet right now. Let me try again in a moment.' "
                                "or 'It looks like there's a connection issue. Could you try again?' "
                                "Be helpful and human-like, not technical.\n"
                            )
                        elif error_type == "network_error":
                            error_guidance = (
                                "\n\nERROR CONTEXT: There's a network or connection issue. "
                                "Respond naturally and helpfully, like: 'I'm having trouble connecting right now. Could you try again in a moment?' "
                                "or 'There seems to be a connection issue. Let me try again.' "
                                "Do NOT ask the user to clarify technical details.\n"
                            )
                        elif error_type == "timeout_error":
                            error_guidance = (
                                "\n\nERROR CONTEXT: The request timed out. "
                                "Respond naturally: 'That took a bit longer than expected. Could you try again?' "
                                "or 'The request timed out. Let me try once more.'\n"
                            )
                        elif error_type == "permission_error":
                            error_guidance = (
                                "\n\nERROR CONTEXT: There's a permission issue accessing the sheet. "
                                "Respond helpfully: 'I'm having trouble accessing your sheet. Could you check the sharing settings?' "
                                "or 'It looks like there might be a permission issue. Could you verify the sheet is shared correctly?'\n"
                            )
                        elif error_type == "not_found_error":
                            error_guidance = (
                                "\n\nERROR CONTEXT: The sheet was not found. "
                                "Respond naturally: 'I couldn't find that sheet. Could you check the link?' "
                                "or 'It looks like the sheet might not be accessible. Could you verify the link?'\n"
                            )

                        if (
                            "sheet_data" in last_error.lower()
                            or "spreadsheet_id" in last_error.lower()
                            or "not defined" in last_error.lower()
                        ):
                            context_info = (
                                "\n\nIMPORTANT CONTEXT:\n"
                                "- The variable 'sheet_data' is automatically available in the execution context.\n"
                                "- Use 'sheet_data.get(\"sheet_id\")' to get the spreadsheet ID.\n"
                                "- Use 'SPREADSHEET_ID' (uppercase) as a convenience variable for the sheet ID.\n"
                                "- Use 'get_sheets_service()' to get an authenticated Google Sheets service.\n"
                                "- The sheet_data dictionary contains: sheet_id, title, sheets (dict of sheet names), total_rows, etc.\n"
                            )

                        retry_prompt = (
                            f"The previous code execution failed with this error: {last_error}\n\n"
                            f"Original user request: {message}\n\n"
                            f"Previous code that failed:\n```python\n{code}\n```\n\n"
                            f"{error_guidance}"
                            f"{context_info}"
                            "Please generate corrected code that fixes this issue. "
                            "Use only allowed imports (os, json, datetime, google, googleapiclient, google.oauth2, google.auth). "
                            "Make sure the code is syntactically correct and uses the Google Sheets API properly. "
                            "Remember: sheet_data and SPREADSHEET_ID are automatically available - you don't need to define them. "
                            "Also provide a brief, friendly assistant_message that acknowledges the retry naturally "
                            "(e.g., 'Let me try a different approach' or 'Hmm, let me fix that'). "
                            "IMPORTANT: Your assistant_message should be natural and human-like - do NOT include technical error details or ask users to clarify technical issues."
                        )

                        retry_llm_response = await self.llm.chat_with_sheet(
                            message=retry_prompt,
                            history=updated_history[-10:],
                            sheet_data=sheet_data,
                        )

                        new_code = retry_llm_response.get("generated_code", "")
                        if new_code and new_code != code:
                            code = new_code
                            # Update assistant message to reflect retry naturally
                            retry_message = retry_llm_response.get("response", "")
                            if retry_message:
                                # Use the LLM's retry message, but make sure it's conversational
                                retry_phrases = [
                                    "Let me try a different approach.",
                                    "Hmm, let me fix that.",
                                    "Let me adjust that for you.",
                                    "I'll try that again with a tweak.",
                                ]
                                import random

                                if not any(
                                    phrase.lower() in retry_message.lower()
                                    for phrase in retry_phrases
                                ):
                                    assistant_message = random.choice(retry_phrases)
                                else:
                                    assistant_message = retry_message
                            else:
                                import random

                                retry_phrases = [
                                    "Let me try a different approach.",
                                    "Hmm, let me fix that.",
                                    "Let me adjust that for you.",
                                ]
                                assistant_message = random.choice(retry_phrases)
                        else:
                            # LLM didn't provide new code, break and show error
                            break

                status = "success"
                if execution_result.get("success"):
                    # Success case - use LLM's message and add execution output
                    message_body = (
                        assistant_message.strip() if assistant_message else ""
                    )
                    message_body = _sanitize_text(message_body)
                    if not message_body:
                        # Generate a more natural success message
                        success_phrases = [
                            "All done! I've completed that for you.",
                            "Perfect! That's been taken care of.",
                            "Great! I've got that logged for you.",
                            "Done! Everything's updated.",
                            "All set! I've taken care of that.",
                        ]
                        import random

                        message_body = random.choice(success_phrases)

                    if retry_count > 0:
                        # Acknowledge the retry naturally
                        retry_acknowledgments = [
                            "Got it working now! ",
                            "There we go! ",
                            "Perfect! ",
                            "All sorted! ",
                        ]
                        import random

                        retry_msg = random.choice(retry_acknowledgments)
                        if not message_body.startswith(
                            ("Got", "There", "Perfect", "All")
                        ):
                            message_body = retry_msg + message_body

                    if execution_result.get("output"):
                        output_text = execution_result.get("output", "").strip()
                        # Filter out technical error messages and step-by-step reporting
                        if output_text:
                            # Remove technical error messages
                            filtered_output = _filter_technical_errors(output_text)

                            # Filter out step-by-step reporting phrases
                            step_phrases = [
                                "checking",
                                "now checking",
                                "verifying",
                                "processing",
                                "connecting",
                                "successfully",
                                "operation completed",
                                "task completed",
                            ]

                            # Check if output contains step-by-step reporting
                            has_step_reporting = any(
                                phrase in filtered_output.lower()
                                for phrase in step_phrases
                            )

                            # If it's step-by-step reporting, don't show it to user
                            # Only show simple confirmations
                            if not has_step_reporting and filtered_output:
                                # Only include if it's a simple, natural confirmation
                                # Don't add technical details or process steps
                                simple_confirmations = [
                                    "done",
                                    "ready",
                                    "set",
                                    "logged",
                                    "added",
                                ]
                                if any(
                                    word in filtered_output.lower()
                                    for word in simple_confirmations
                                ):
                                    # It's a simple confirmation, but don't duplicate the message
                                    # The assistant_message already confirms, so skip output
                                    pass
                    elif execution_result.get("warnings"):
                        status = "warning"
                        warning_text = execution_result.get("warnings", "").strip()
                        if warning_text:
                            # Filter technical errors from warnings too
                            filtered_warning = _filter_technical_errors(warning_text)
                            if filtered_warning:
                                message_body += f"\n\nNote: {filtered_warning}"
                else:
                    # Failure case after all retries - let LLM decide how to respond naturally
                    status = "error"
                    error_msg = last_error or execution_result.get(
                        "error", "Unknown error occurred"
                    )

                    # Detect specific error types for better handling
                    error_type = None
                    if not sheet_data or (
                        sheet_data and not sheet_data.get("sheet_id")
                    ):
                        error_type = "sheet_data_unavailable"
                    elif (
                        "sheet_data" in error_msg.lower()
                        or "spreadsheet_id" in error_msg.lower()
                    ):
                        error_type = "sheet_data_unavailable"
                    elif (
                        "network" in error_msg.lower()
                        or "connection" in error_msg.lower()
                        or "http" in error_msg.lower()
                    ):
                        error_type = "network_error"
                    elif "timeout" in error_msg.lower():
                        error_type = "timeout_error"
                    elif (
                        "permission" in error_msg.lower() or "403" in error_msg.lower()
                    ):
                        error_type = "permission_error"
                    elif "not found" in error_msg.lower() or "404" in error_msg.lower():
                        error_type = "not_found_error"

                    # Ask LLM to generate a natural, helpful response to the error
                    error_context = f"An error occurred while trying to complete your request: {error_msg[:200]}"
                    if error_type:
                        error_context += f"\nError type: {error_type}"

                    error_prompt = (
                        f"{error_context}\n\n"
                        f"Original user request: {message}\n\n"
                        "Please provide a natural, helpful response to the user. "
                        "Do NOT include technical error details or ask the user to clarify technical issues. "
                        "Instead, respond like a helpful friend would:\n"
                        "- For network/connection issues: 'I'm having trouble connecting right now. Could you try again in a moment?'\n"
                        "- For sheet access issues: 'I'm having trouble accessing your sheet right now. Could you check if it's still shared?'\n"
                        "- For timeout issues: 'That took longer than expected. Could you try again?'\n"
                        "- For permission issues: 'It looks like there might be a permission issue. Could you check the sharing settings?'\n"
                        "- For general errors: Be helpful and suggest trying again, but keep it natural and human-like.\n\n"
                        "Your response should be ONE short, natural phrase - like texting a friend. "
                        "Do NOT say things like 'I ran into an issue' or 'Could you clarify' - just be helpful and natural."
                    )

                    # Get LLM response for the error
                    error_history = [
                        m
                        async for m in db.messages.find(
                            {"conversation_id": conversation_id}
                        ).sort("timestamp", 1)
                    ]

                    try:
                        error_llm_response = await self.llm.chat_with_sheet(
                            message=error_prompt,
                            history=error_history[-10:],
                            sheet_data=sheet_data,
                        )
                        message_body = error_llm_response.get("response", "")
                    except Exception:
                        # If LLM fails, use fallback messages
                        message_body = None

                    # Fallback to specific error handling if LLM didn't provide a good response
                    if not message_body or len(message_body) < 10:
                        if error_type == "sheet_data_unavailable":
                            message_body = (
                                "I'm having trouble accessing your sheet right now. "
                                "Could you try again in a moment?"
                            )
                        elif error_type == "network_error":
                            message_body = (
                                "I'm having trouble connecting right now. "
                                "Could you try again in a moment? If it keeps happening, check your internet connection."
                            )
                        elif error_type == "timeout_error":
                            message_body = (
                                "That took longer than expected. "
                                "Could you try again?"
                            )
                        elif error_type == "permission_error":
                            message_body = (
                                "I'm having trouble accessing your sheet - it looks like a permissions issue. "
                                "Could you check the sharing settings?"
                            )
                        elif error_type == "not_found_error":
                            if conversation and conversation.get("active_sheet"):
                                message_body = (
                                    "I'm having a bit of trouble accessing the sheet right now. "
                                    "Could you try again in a moment?"
                                )
                            else:
                                message_body = (
                                    "I couldn't find that Google Sheet. "
                                    "Could you check the link?"
                                )
                        else:
                            message_body = (
                                "I had some trouble with that. " "Could you try again?"
                            )

                    message_body = _sanitize_text(message_body)

                response_msg = {
                    "_id": f"msg_{int(datetime.now(timezone.utc).timestamp() * 1000)}",
                    "conversation_id": conversation_id,
                    "sender": "assistant",
                    "message": message_body,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "action": "execute",
                    "status": status,
                }

                await db.messages.insert_one(response_msg)
                await self._record_usage(
                    db=db,
                    conversation_id=conversation_id,
                    user_message_id=user_msg_id,
                    assistant_message=response_msg,
                    llm_payload=llm_response,
                    execution_result={
                        "success": bool(execution_result.get("success")),
                        "output": execution_result.get("output"),
                        "error": execution_result.get("error"),
                        "notes": execution_result.get("warnings"),
                        "code": code,
                    },
                    sheet_context=sheet_context,
                    user_message_text=message,
                )
                result = {
                    "conversation_id": conversation_id,
                    "message": message_body,
                    "action": "execute",
                    "status": status,
                }
                # Add sheet context to response
                if sheet_context:
                    result["active_sheet"] = {
                        "sheet_id": sheet_context.get("sheet_id"),
                        "title": sheet_context.get("title"),
                        "url": sheet_context.get("url"),
                    }
                return result

        # Simple response (no execution needed)
        base_message = (
            assistant_message.strip()
            if assistant_message
            else llm_response.get("raw_response", "")
        )
        base_message = _sanitize_text(base_message)
        if not base_message:
            # Generate a more natural acknowledgment
            acknowledgment_phrases = [
                "Got it! I've noted that.",
                "Understood! I'll keep that in mind.",
                "Sure thing! I've got that.",
                "Noted! Thanks for letting me know.",
                "Perfect! I've got that down.",
            ]
            import random

            base_message = random.choice(acknowledgment_phrases)
        response_msg = {
            "_id": f"msg_{int(datetime.now(timezone.utc).timestamp() * 1000)}",
            "conversation_id": conversation_id,
            "sender": "assistant",
            "message": base_message,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "action": action,
            "status": "info",
        }
        await db.messages.insert_one(response_msg)

        # Generate title from first user message if conversation doesn't have one
        conv_check = await db.conversations.find_one({"_id": conversation_id})
        if conv_check and (
            not conv_check.get("title")
            or conv_check.get("title", "").startswith("Chat ")
        ):
            # Generate a title from the first user message (truncate to 50 chars)
            title = message[:50].strip()
            if len(message) > 50:
                title += "..."
            if not title:
                title = f"Chat {conversation_id[-6:]}"
            await db.conversations.update_one(
                {"_id": conversation_id},
                {"$set": {"title": title}},
            )

        await self._record_usage(
            db=db,
            conversation_id=conversation_id,
            user_message_id=user_msg_id,
            assistant_message=response_msg,
            llm_payload=llm_response,
            execution_result=None,
            sheet_context=sheet_context,
            user_message_text=message,
        )
        result = {
            "conversation_id": conversation_id,
            "message": base_message,
            "action": action,
            "status": "info",
        }
        # Add sheet context to response
        if sheet_context:
            result["active_sheet"] = {
                "sheet_id": sheet_context.get("sheet_id"),
                "title": sheet_context.get("title"),
                "url": sheet_context.get("url"),
            }
        return result

    @staticmethod
    def _detect_sheet_url(text: Optional[str]) -> Optional[str]:
        if not text:
            return None
        match = SHEET_URL_PATTERN.search(text)
        if match:
            return match.group(1)
        return None

    async def _persist_sheet_context(
        self,
        conversation_id: str,
        db,
        sheet_identifier: Optional[str],
        sheet_data: Dict[str, Any],
    ) -> Dict[str, Any]:
        if db is None or not sheet_data:
            return {}

        sheet_id = sheet_data.get("sheet_id")
        title = sheet_data.get("title")
        sheet_names = list((sheet_data.get("sheets") or {}).keys())
        total_rows = sheet_data.get("total_rows", 0)
        timestamp = datetime.now(timezone.utc).isoformat()

        if sheet_identifier and sheet_identifier.startswith("http"):
            sheet_url = sheet_identifier
        elif sheet_id:
            sheet_url = f"https://docs.google.com/spreadsheets/d/{sheet_id}"
        else:
            sheet_url = sheet_identifier or ""

        context = {
            "sheet_id": sheet_id,
            "title": title,
            "url": sheet_url,
            "sheet_names": sheet_names,
            "total_rows": total_rows,
            "last_loaded_at": timestamp,
        }

        await db.conversations.update_one(
            {"_id": conversation_id},
            {
                "$set": {"active_sheet": context},
                "$push": {
                    "sheet_history": {
                        "$each": [{**context, "timestamp": timestamp}],
                        "$slice": -10,
                    }
                },
            },
        )

        return context

    async def _record_usage(
        self,
        *,
        db,
        conversation_id: str,
        user_message_id: str,
        assistant_message: Optional[Dict[str, Any]],
        llm_payload: Optional[Dict[str, Any]],
        execution_result: Optional[Dict[str, Any]],
        sheet_context: Optional[Dict[str, Any]],
        user_message_text: Optional[str] = None,
    ) -> None:
        if db is None:
            return

        log_doc: Dict[str, Any] = {
            "_id": f"log_{int(datetime.now(timezone.utc).timestamp() * 1000)}",
            "conversation_id": conversation_id,
            "user_message_id": user_message_id,
            "assistant_message_id": (
                assistant_message.get("_id") if assistant_message else None
            ),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "status": (assistant_message or {}).get("status"),
            "action": (assistant_message or {}).get("action"),
            "assistant_message": (assistant_message or {}).get("message"),
            "user_message": user_message_text,
            "sheet_context": sheet_context,
        }

        if llm_payload:
            plan = llm_payload.get("plan")
            if isinstance(plan, str):
                plan = [plan]
            log_doc["llm"] = {
                "action": llm_payload.get("action"),
                "plan": plan,
                "clarification_question": llm_payload.get("clarification_question"),
                "raw_response": llm_payload.get("raw_response"),
                "generated_code": llm_payload.get("generated_code"),
            }

        if execution_result is not None:
            log_doc["execution_result"] = execution_result

        await db.usage_logs.insert_one(log_doc)

    async def _log_admin_error(
        self,
        *,
        db,
        conversation_id: str,
        error_type: str,
        error_message: str,
        sheet_id: Optional[str] = None,
        access_info: Optional[Dict[str, Any]] = None,
        user_email: Optional[str] = None,
    ) -> None:
        """Log errors to admin logs for monitoring and debugging."""
        if db is None:
            return

        error_doc: Dict[str, Any] = {
            "_id": f"error_{int(datetime.now(timezone.utc).timestamp() * 1000)}",
            "conversation_id": conversation_id,
            "error_type": error_type,
            "error_message": error_message,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "sheet_id": sheet_id,
            "user_email": user_email,
        }

        if access_info:
            error_doc["access_info"] = {
                "has_access": access_info.get("has_access"),
                "error_type": access_info.get("error_type"),
                "service_account_email": access_info.get("service_account_email"),
            }

        # Store in admin_errors collection (or usage_logs with error flag)
        try:
            await db.admin_errors.insert_one(error_doc)
        except Exception:
            # Fallback to usage_logs if admin_errors collection doesn't exist
            error_doc["status"] = "error"
            error_doc["action"] = "admin_error"
            await db.usage_logs.insert_one(error_doc)

    def _log_error_to_readme(
        self,
        error_type: str,
        error_message: str,
        sheet_id: Optional[str] = None,
        access_info: Optional[Dict[str, Any]] = None,
        user_email: Optional[str] = None,
        conversation_id: Optional[str] = None,
        full_error_response: Optional[Dict[str, Any]] = None,
    ) -> None:
        """
        Log errors to a README file for tracking and debugging access issues.
        This helps track errors when users try to grant access.
        """
        try:
            # Get backend directory path
            backend_dir = Path(__file__).parent.parent.parent
            readme_path = backend_dir / "GOOGLE_SHEETS_ACCESS_ERRORS.md"

            # Prepare error entry
            timestamp = datetime.now(timezone.utc).isoformat()

            error_entry = f"""
---

## Error Log Entry - {timestamp}

### Error Type
{error_type}

### Error Message
```
{error_message}
```

### Sheet Information
- **Sheet ID**: {sheet_id or "Not provided"}
- **Conversation ID**: {conversation_id or "Not provided"}
- **User Email**: {user_email or "Not provided"}

### Access Information
"""

            if access_info:
                error_entry += f"""
- **Has Access**: {access_info.get("has_access", "Unknown")}
- **Access Error Type**: {access_info.get("error_type", "Unknown")}
- **Service Account Email**: {access_info.get("service_account_email", "Not available")}
- **Instructions Provided**: {access_info.get("instructions", "None")[:200]}...
"""
            else:
                error_entry += "No access information available.\n"

            # Add full error response if provided
            if full_error_response:
                error_entry += f"""
### Full Error Response
```json
{json.dumps(full_error_response, indent=2)}
```
"""

            # Add environment info
            error_entry += f"""
### Environment Information
- **GOOGLE_APPLICATION_CREDENTIALS**: {os.getenv("GOOGLE_APPLICATION_CREDENTIALS", "Not set")}
- **GOOGLE_CLOUD_PROJECT**: {os.getenv("GOOGLE_CLOUD_PROJECT", "Not set")}
- **Timestamp**: {timestamp}

---
"""

            # Append to README file
            # Create file with header if it doesn't exist
            if not readme_path.exists():
                header = """# Google Sheets Access Errors Log

This file automatically logs errors encountered when trying to grant access to Google Sheets.
Use this information to track and debug access issues.

**Note**: This file is automatically generated. Do not edit manually.

---
"""
                with open(readme_path, "w", encoding="utf-8") as f:
                    f.write(header)

            # Append error entry
            with open(readme_path, "a", encoding="utf-8") as f:
                f.write(error_entry)

        except Exception as e:
            # Don't fail if logging fails - just print a warning
            print(f"Warning: Failed to log error to README: {e}")

    async def check_and_notify_sheet_access(
        self,
        conversation_id: str,
        sheet_identifier: str,
        db=None,
        conversation: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Check if access to a Google Sheet has been granted and notify the user.
        This should be called periodically or when user indicates they've granted access.

        Returns:
            {
                "has_access": bool,
                "message": str,  # User-friendly message
                "sheet_data": Optional[Dict],  # Sheet data if access granted
            }
        """
        if db is None:
            return {
                "has_access": False,
                "message": "Unable to check access. Please try again.",
                "sheet_data": None,
            }

        conversation = conversation or await db.conversations.find_one(
            {"_id": conversation_id}
        )
        user_email = conversation.get("oauth_user_email") if conversation else None

        # Check access status
        access_info = await self.sheet_processor.check_sheet_access(
            sheet_identifier, user_email=user_email, db=db
        )

        if access_info.get("has_access"):
            # Access granted! Try to load the sheet
            try:
                sheet_data = await self.sheet_processor.load_google_sheets(
                    sheet_identifier, user_email=user_email, db=db
                )
                sheet_context = await self._persist_sheet_context(
                    conversation_id=conversation_id,
                    db=db,
                    sheet_identifier=sheet_identifier,
                    sheet_data=sheet_data,
                )

                # Update conversation title with sheet name/title
                sheet_title = sheet_data.get("title", "your sheet")
                if sheet_title:
                    await db.conversations.update_one(
                        {"_id": conversation_id},
                        {"$set": {"title": sheet_title}},
                    )

                # Create success notification message
                success_msg = (
                    f"Great news! I can now access your Google Sheet '{sheet_title}'. "
                    f"I'm ready to help you track and log data. What would you like to do?"
                )

                # Save notification message
                notification_msg = {
                    "_id": f"msg_{int(datetime.now(timezone.utc).timestamp() * 1000)}",
                    "conversation_id": conversation_id,
                    "sender": "assistant",
                    "message": success_msg,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "action": "notify",
                    "status": "success",
                    "sheet_access_granted": True,
                }
                await db.messages.insert_one(notification_msg)

                return {
                    "has_access": True,
                    "message": success_msg,
                    "sheet_data": sheet_data,
                }
            except Exception as e:
                # Access check passed but loading failed
                error_msg = (
                    f"I can see the sheet, but I'm having trouble loading it: {str(e)}. "
                    "Please try again in a moment."
                )
                await self._log_admin_error(
                    db=db,
                    conversation_id=conversation_id,
                    error_type="sheet_load_after_access",
                    error_message=str(e),
                    sheet_id=access_info.get("sheet_id"),
                    access_info=access_info,
                    user_email=user_email,
                )

                # Log to README
                self._log_error_to_readme(
                    error_type="sheet_load_after_access",
                    error_message=str(e),
                    sheet_id=access_info.get("sheet_id"),
                    access_info=access_info,
                    user_email=user_email,
                    conversation_id=conversation_id,
                    full_error_response={
                        "error_type": "sheet_load_after_access",
                        "error_message": str(e),
                        "access_info": access_info,
                        "sheet_identifier": sheet_identifier,
                        "note": "Access check passed but loading failed",
                    },
                )

                return {
                    "has_access": False,
                    "message": error_msg,
                    "sheet_data": None,
                }
        else:
            # Still no access - log this attempt
            instructions = access_info.get(
                "instructions", "Please check the sharing settings."
            )

            # Log access check failure to README
            self._log_error_to_readme(
                error_type="access_check_failed",
                error_message=f"Access check failed: {access_info.get('error_message', 'Unknown error')}",
                sheet_id=access_info.get("sheet_id"),
                access_info=access_info,
                user_email=user_email,
                conversation_id=conversation_id,
                full_error_response={
                    "error_type": "access_check_failed",
                    "error_message": access_info.get("error_message"),
                    "access_info": access_info,
                    "sheet_identifier": sheet_identifier,
                    "note": "User attempted to grant access but access check still failed",
                },
            )

            return {
                "has_access": False,
                "message": instructions,
                "sheet_data": None,
            }
