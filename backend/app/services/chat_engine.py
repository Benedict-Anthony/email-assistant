"""Chat engine for processing user messages with LLM and sheet operations."""

import os
import re
from datetime import datetime, timezone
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

        sheet_identifier = None
        if file_data and file_type == "google_sheets":
            sheet_identifier = str(file_data).strip()
        else:
            inline_match = self._detect_sheet_url(message)
            if inline_match:
                sheet_identifier = inline_match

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
        sheet_data = None
        sheet_context = None
        sheet_error_response = None

        if sheet_identifier:
            try:
                sheet_data = await self.sheet_processor.load_google_sheets(
                    sheet_identifier
                )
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
                            "sheet_reference.sheet_id": sheet_context.get("sheet_id"),
                            "sheet_reference.sheet_title": sheet_context.get("title"),
                        }
                    },
                )
            except RuntimeError as e:
                sheet_error_response = str(e)
        elif conversation and conversation.get("active_sheet"):
            try:
                fallback_identifier = conversation["active_sheet"].get(
                    "sheet_id"
                ) or conversation["active_sheet"].get("url")
                if fallback_identifier:
                    sheet_data = await self.sheet_processor.load_google_sheets(
                        fallback_identifier
                    )
                    sheet_context = await self._persist_sheet_context(
                        conversation_id=conversation_id,
                        db=db,
                        sheet_identifier=fallback_identifier,
                        sheet_data=sheet_data,
                    )
            except RuntimeError as e:
                sheet_error_response = str(e)

        if sheet_error_response:
            response_msg = {
                "_id": f"msg_{int(datetime.now(timezone.utc).timestamp() * 1000)}",
                "conversation_id": conversation_id,
                "sender": "assistant",
                "message": (
                    "I couldn't access the Google Sheet that was provided.\n\n"
                    f"Reason: {sheet_error_response}\n"
                    "Please double-check the sharing permissions and send the link again."
                ),
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "error": True,
                "status": "error",
            }
            await db.messages.insert_one(response_msg)
            await self._record_usage(
                db=db,
                conversation_id=conversation_id,
                user_message_id=user_msg_id,
                assistant_message=response_msg,
                llm_payload=None,
                execution_result=None,
                sheet_context=sheet_context,
                user_message_text=message,
            )
            return {
                "conversation_id": conversation_id,
                "message": response_msg["message"],
                "status": "error",
                "error": True,
            }

        if sheet_data is None and not (
            conversation and conversation.get("active_sheet")
        ):
            reminder_message = (
                "I'm ready to help, but I need access to a Google Sheet first. "
                "Please share the sheet's link so I can track your updates."
            )
            response_msg = {
                "_id": f"msg_{int(datetime.now(timezone.utc).timestamp() * 1000)}",
                "conversation_id": conversation_id,
                "sender": "assistant",
                "message": reminder_message,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "action": "clarify",
                "needs_clarification": True,
                "status": "needs_sheet",
            }
            await db.messages.insert_one(response_msg)
            await self._record_usage(
                db=db,
                conversation_id=conversation_id,
                user_message_id=user_msg_id,
                assistant_message=response_msg,
                llm_payload=None,
                execution_result=None,
                sheet_context=None,
                user_message_text=message,
            )
            return {
                "conversation_id": conversation_id,
                "message": reminder_message,
                "needs_clarification": True,
                "action": "clarify",
                "status": "needs_sheet",
            }

        # Get LLM response
        llm_response = await self.llm.chat_with_sheet(
            message=message,
            history=history[-10:],  # Last 10 messages for context
            sheet_data=sheet_data,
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

                for attempt in range(max_retries + 1):
                    execution_result = await self.code_executor.execute_code(
                        code=code, sheet_data=sheet_data, safe_mode=True
                    )

                    if execution_result.get("success"):
                        break

                    last_error = execution_result.get("error", "Unknown error occurred")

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

                        # Ask LLM to fix the code based on the error
                        retry_prompt = (
                            f"The previous code execution failed with this error: {last_error}\n\n"
                            f"Original request: {message}\n\n"
                            f"Previous code that failed:\n```python\n{code}\n```\n\n"
                            "Please generate corrected code that fixes this issue. "
                            "Use only allowed imports (os, json, datetime, google, googleapiclient, google.oauth2, google.auth). "
                            "Make sure the code is syntactically correct and uses the Google Sheets API properly."
                        )

                        retry_llm_response = await self.llm.chat_with_sheet(
                            message=retry_prompt,
                            history=updated_history[-10:],
                            sheet_data=sheet_data,
                        )

                        new_code = retry_llm_response.get("generated_code", "")
                        if new_code and new_code != code:
                            code = new_code
                            # Update assistant message to reflect retry
                            assistant_message = retry_llm_response.get(
                                "response", "Let me try a different approach."
                            )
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
                        message_body = "Done! I've completed your request."

                    if retry_count > 0:
                        message_body = (
                            f"Got it! {message_body}"
                            if not message_body.startswith("Got")
                            else message_body
                        )

                    if execution_result.get("output"):
                        output_text = execution_result.get("output", "").strip()
                        # Filter out technical error messages from output
                        if output_text:
                            # Remove technical error messages
                            filtered_output = _filter_technical_errors(output_text)
                            if filtered_output:
                                message_body += f"\n\n{filtered_output}"
                    elif execution_result.get("warnings"):
                        status = "warning"
                        warning_text = execution_result.get("warnings", "").strip()
                        if warning_text:
                            # Filter technical errors from warnings too
                            filtered_warning = _filter_technical_errors(warning_text)
                            if filtered_warning:
                                message_body += f"\n\nNote: {filtered_warning}"
                else:
                    # Failure case after retries - generate conversational error message
                    status = "error"
                    error_msg = last_error or execution_result.get(
                        "error", "Unknown error occurred"
                    )

                    # Convert technical errors to conversational messages
                    if "Import not allowed" in error_msg:
                        import_name = error_msg.replace(
                            "Import not allowed: ", ""
                        ).strip()
                        message_body = (
                            f"I tried a couple of different approaches, but I'm having trouble with a library called '{import_name}' that isn't available. "
                            f"Could you help me understand what you're trying to accomplish? Maybe I can find another way to do it."
                        )
                    elif "Syntax error" in error_msg:
                        message_body = (
                            "I tried fixing the code a couple of times, but I'm still running into syntax issues. "
                            "Could you tell me more about what you want to do? I might need to approach this differently."
                        )
                    elif "Permission denied" in error_msg or "403" in error_msg:
                        message_body = (
                            "I tried a few times, but I'm still having trouble accessing your Google Sheet. "
                            "This usually means the sheet needs to be shared with the service account email. "
                            "Could you check the sharing permissions and make sure the service account has editor access?"
                        )
                    elif "not found" in error_msg.lower() or "404" in error_msg:
                        message_body = (
                            "I tried accessing the Google Sheet, but I can't find it. "
                            "Could you double-check the link and make sure it's accessible? "
                            "Also, please make sure the sheet is shared with the service account."
                        )
                    elif (
                        "GOOGLE_APPLICATION_CREDENTIALS" in error_msg
                        or "GOOGLE_APPLICATION_CREDENTIALS_JSON" in error_msg
                    ):
                        message_body = (
                            "I'm having trouble connecting to Google Sheets after a few attempts. "
                            "The authentication setup might need to be checked. "
                            "Could you verify the service account credentials are configured correctly?"
                        )
                    else:
                        # Generic friendly error message after retries
                        error_detail = (
                            error_msg.split("\n")[0].strip()
                            if error_msg
                            else "something went wrong"
                        )
                        message_body = (
                            f"I tried a couple of times, but I'm still running into this issue: {error_detail}. "
                            "Could you help me understand what you're trying to do? Maybe we can find a different approach together."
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
                return {
                    "conversation_id": conversation_id,
                    "message": message_body,
                    "action": "execute",
                    "status": status,
                }

        # Simple response (no execution needed)
        base_message = (
            assistant_message.strip()
            if assistant_message
            else llm_response.get("raw_response", "")
        )
        base_message = _sanitize_text(base_message)
        if not base_message:
            base_message = "I have noted your request."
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
        return {
            "conversation_id": conversation_id,
            "message": base_message,
            "action": action,
            "status": "info",
        }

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
