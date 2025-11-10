"""Chat engine for processing user messages with LLM and sheet operations."""

import os
import re
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from app.services.code_executor import CodeExecutor
from app.services.llm_engine import GeminiClient
from app.services.sheet_processor import SheetProcessor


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
    ) -> Dict[str, Any]:
        """
        Process a chat message with optional Google Sheets URL.
        Returns response with clarification, code preview, or execution results.
        """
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

        # Process Google Sheets URL if provided
        sheet_data = None
        if file_data and file_type == "google_sheets":
            try:
                sheet_data = await self.sheet_processor.load_google_sheets(file_data)
            except RuntimeError as e:
                # Handle sheet loading errors gracefully
                error_msg = str(e)
                response_msg = {
                    "_id": f"msg_{int(datetime.now(timezone.utc).timestamp() * 1000)}",
                    "conversation_id": conversation_id,
                    "sender": "assistant",
                    "message": (
                        f"I apologize, but I was unable to access the Google Sheet you provided.\n\n"
                        f"**Error:** {error_msg}\n\n"
                        f"**Possible solutions:**\n"
                        f"- Ensure the Google Sheet is shared with the service account email\n"
                        f"- Check that the sheet URL is correct and accessible\n"
                        f"- Verify your network connection\n"
                        f"- Try again after a few moments\n\n"
                        f"Once the sheet is accessible, I'll be happy to help you with your request!"
                    ),
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "error": True,
                }
                await db.messages.insert_one(response_msg)
                return {
                    "conversation_id": conversation_id,
                    "message": response_msg["message"],
                    "error": True,
                }

        # Get LLM response
        llm_response = await self.llm.chat_with_sheet(
            message=message,
            history=history[-10:],  # Last 10 messages for context
            sheet_data=sheet_data,
        )

        action = llm_response.get("action", "respond")
        assistant_message = llm_response.get("response", "")
        plan_steps = llm_response.get("plan") or []

        def _sanitize_text(message_text: str) -> str:
            if not message_text:
                return ""
            cleaned = message_text.replace("**", "")
            cleaned = cleaned.replace("__", "")
            cleaned = cleaned.replace("*", "")
            cleaned = cleaned.replace("`", "")
            cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
            return cleaned.strip()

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
            }
            if plan_steps:
                response_msg["plan"] = plan_steps
            await db.messages.insert_one(response_msg)
            return {
                "conversation_id": conversation_id,
                "message": clarification_message,
                "needs_clarification": True,
                "clarification_question": llm_response.get("clarification_question"),
                "action": "clarify",
                "plan": plan_steps or None,
            }

        # Generate code preview if LLM suggests execution
        if llm_response.get("suggest_execution"):
            code = llm_response.get("generated_code", "")
            if code:
                execution_result = await self.code_executor.execute_code(
                    code=code, sheet_data=sheet_data, safe_mode=True
                )

                clean_execution = {
                    "success": bool(execution_result.get("success")),
                    "output": execution_result.get("output"),
                    "error": execution_result.get("error"),
                    "notes": execution_result.get("warnings"),
                }

                message_body = assistant_message.strip() if assistant_message else ""
                message_body = _sanitize_text(message_body)
                if not message_body:
                    message_body = "I've processed your request."

                if execution_result.get("success"):
                    if execution_result.get("output"):
                        message_body += (
                            "\n\nTask Status: Success\n"
                            f"Result:\n{execution_result['output']}"
                        )
                    elif execution_result.get("warnings"):
                        message_body += (
                            "\n\nTask Status: Completed with warnings\n"
                            f"Warnings:\n{execution_result['warnings']}"
                        )
                    else:
                        message_body += "\n\nTask Status: Success"
                else:
                    error_msg = execution_result.get("error", "Unknown error occurred")
                    message_body += (
                        "\n\nTask Status: Failed\n"
                        f"Error: {error_msg}\n"
                        "Please verify the sheet permissions, your network connection, and the provided details."
                    )
                message_body = _sanitize_text(message_body)

                response_msg = {
                    "_id": f"msg_{int(datetime.now(timezone.utc).timestamp() * 1000)}",
                    "conversation_id": conversation_id,
                    "sender": "assistant",
                    "message": message_body,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "action": "execute",
                    "execution": clean_execution,
                }
                if plan_steps:
                    response_msg["plan"] = plan_steps

                await db.messages.insert_one(response_msg)
                return {
                    "conversation_id": conversation_id,
                    "message": message_body,
                    "action": "execute",
                    "execution": clean_execution,
                    "plan": plan_steps or None,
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
        }
        if plan_steps:
            response_msg["plan"] = plan_steps
        await db.messages.insert_one(response_msg)
        return {
            "conversation_id": conversation_id,
            "message": base_message,
            "action": action,
            "plan": plan_steps or None,
        }
