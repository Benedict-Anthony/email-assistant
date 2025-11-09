"""Chat engine for processing user messages with LLM and sheet operations."""

import os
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

        # Check if LLM needs clarification
        if llm_response.get("needs_clarification"):
            response_msg = {
                "_id": f"msg_{int(datetime.now(timezone.utc).timestamp() * 1000)}",
                "conversation_id": conversation_id,
                "sender": "assistant",
                "message": llm_response["response"],
                "needs_clarification": True,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
            await db.messages.insert_one(response_msg)
            return {
                "conversation_id": conversation_id,
                "message": llm_response["response"],
                "needs_clarification": True,
                "clarification_question": llm_response.get("clarification_question"),
            }

        # Generate code preview if LLM suggests execution
        if llm_response.get("suggest_execution"):
            code = llm_response.get("generated_code", "")
            if code:
                # Generate preview/diff first
                preview = await self.code_executor.generate_preview(
                    code=code, sheet_data=sheet_data
                )

                # Actually execute the code
                execution_result = await self.code_executor.execute_code(
                    code=code, sheet_data=sheet_data, safe_mode=True
                )

                # Build response message with honest feedback
                if execution_result.get("success"):
                    # Success case - be clear about what was accomplished
                    execution_message = (
                        f"I've executed the code to complete your request.\n\n"
                    )

                    # Check if there's actual output or if execution was silent
                    if execution_result.get("output"):
                        execution_message += (
                            f"✅ **Task completed successfully!**\n\n"
                            f"**Execution Output:**\n{execution_result['output']}\n\n"
                        )
                    elif execution_result.get("warnings"):
                        # There might be warnings but no output
                        execution_message += (
                            f"⚠️ **Code executed with warnings:**\n\n"
                            f"**Warnings:**\n{execution_result['warnings']}\n\n"
                        )
                    else:
                        # No output - this might mean the code didn't actually run or had a silent error
                        # Check if we can verify execution
                        execution_message += (
                            f"⚠️ **Code executed, but no output was captured.**\n\n"
                            f"This could mean:\n"
                            f"- The code ran but didn't produce any output\n"
                            f"- The function may not have been called correctly\n"
                            f"- There might have been a silent error (e.g., early return, exception caught inside function)\n"
                            f"- The function may have failed silently\n\n"
                            f"**Please check your Google Sheet to verify if the changes were applied.**\n"
                            f"If nothing changed, there may have been an issue with:\n"
                            f"- Missing GOOGLE_APPLICATION_CREDENTIALS environment variable\n"
                            f"- Permission issues (service account not shared with the sheet)\n"
                            f"- Network connectivity issues\n"
                            f"- An error that was caught inside the function\n\n"
                        )

                    # Add the original LLM explanation if it's helpful
                    if (
                        llm_response.get("response")
                        and "```python" not in llm_response["response"]
                    ):
                        execution_message += (
                            f"**What was attempted:**\n{llm_response['response']}\n\n"
                        )
                else:
                    # Failure case - be honest and helpful
                    error_msg = execution_result.get("error", "Unknown error occurred")
                    execution_message = (
                        f"{llm_response['response']}\n\n"
                        f"⚠️ **I attempted to execute the task, but encountered an issue:**\n\n"
                        f"**Error:** {error_msg}\n\n"
                        f"I apologize, but I was not able to complete your request. "
                        f"This could be due to:\n"
                        f"- Permission issues with the Google Sheet\n"
                        f"- Network connectivity problems\n"
                        f"- An issue with the generated code\n"
                        f"- Missing required credentials or configuration\n\n"
                        f"**What you can do:**\n"
                        f"- Check that the Google Sheet is shared with the service account\n"
                        f"- Verify your network connection\n"
                        f"- Try rephrasing your request or breaking it into smaller steps\n"
                        f"- Check the code preview below to see what was attempted"
                    )

                response_msg = {
                    "_id": f"msg_{int(datetime.now(timezone.utc).timestamp() * 1000)}",
                    "conversation_id": conversation_id,
                    "sender": "assistant",
                    "message": execution_message,
                    "code_preview": code,
                    "diff_preview": preview,
                    "execution_result": execution_result,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
                await db.messages.insert_one(response_msg)
                return {
                    "conversation_id": conversation_id,
                    "message": execution_message,
                    "code_preview": code,
                    "diff_preview": preview,
                    "execution_result": execution_result,
                }

        # Simple response (no execution needed)
        response_msg = {
            "_id": f"msg_{int(datetime.now(timezone.utc).timestamp() * 1000)}",
            "conversation_id": conversation_id,
            "sender": "assistant",
            "message": llm_response["response"],
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        await db.messages.insert_one(response_msg)
        return {
            "conversation_id": conversation_id,
            "message": llm_response["response"],
        }
