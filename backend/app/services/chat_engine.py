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
            sheet_data = await self.sheet_processor.load_google_sheets(file_data)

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

                # Build response message
                if execution_result.get("success"):
                    execution_message = (
                        f"{llm_response['response']}\n\n✅ Code executed successfully!"
                    )
                    if execution_result.get("output"):
                        execution_message += (
                            f"\n\nOutput:\n{execution_result['output']}"
                        )
                else:
                    execution_message = f"{llm_response['response']}\n\n❌ Code execution failed: {execution_result.get('error', 'Unknown error')}"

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
