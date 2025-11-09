"""LLM engine using Google Vertex AI Gemini for chat and reasoning."""

import os
from typing import List, Optional

from app.core.config import settings


class GeminiClient:
    def __init__(self):
        # Lazy import Vertex AI SDK to avoid import errors at app startup
        from vertexai import init as vertexai_init  # type: ignore
        from vertexai.generative_models import GenerativeModel  # type: ignore

        # Use settings from config (loaded from .env file)
        project = settings.google_cloud_project
        location = settings.vertex_ai_location
        if not project:
            raise RuntimeError(
                "GOOGLE_CLOUD_PROJECT not set. "
                "Please set it in your .env file or environment variables."
            )

        vertexai_init(project=project, location=location)

        # Use gemini-2.5-flash and gemini-2.5-pro as defaults
        fast_model_name = os.getenv("GEMINI_FAST_MODEL", "gemini-2.5-flash")
        reasoning_model_name = os.getenv("GEMINI_REASONING_MODEL", "gemini-2.5-pro")

        # Try to initialize models with fallback options
        model_variants_fast = [
            fast_model_name,
            "gemini-2.5-flash",
            "gemini-2.5-flash-001",
            "gemini-1.5-flash",
            "gemini-1.5-flash-001",
        ]

        model_variants_reasoning = [
            reasoning_model_name,
            "gemini-2.5-pro",
            "gemini-2.5-pro-001",
            "gemini-1.5-pro",
            "gemini-1.5-pro-001",
        ]

        # Try to initialize fast model
        self.fast_model = None
        for model_name in model_variants_fast:
            try:
                self.fast_model = GenerativeModel(model_name)
                break
            except Exception:
                continue

        if self.fast_model is None:
            raise RuntimeError(
                f"Could not initialize Gemini fast model. Tried: {', '.join(model_variants_fast)}. "
                f"Please check:\n"
                f"1. Vertex AI API is enabled in project '{project}'\n"
                f"2. Service account has 'Vertex AI User' role\n"
                f"3. Set GEMINI_FAST_MODEL env var with a valid model name\n"
                f"See: https://cloud.google.com/vertex-ai/generative-ai/docs/learn/model-versions"
            )

        # Try to initialize reasoning model
        self.reasoning_model = self.fast_model  # Default to fast model
        for model_name in model_variants_reasoning:
            try:
                self.reasoning_model = GenerativeModel(model_name)
                break
            except Exception:
                continue  # Fall back to fast_model if reasoning model fails

    def extract_intent(self, messages: List[dict]) -> dict:
        prompt = self._build_intent_prompt(messages)
        result = self.fast_model.generate_content(prompt)
        return {"intent": result.text}

    def summarize_thread(self, messages: List[dict]) -> dict:
        prompt = self._build_summary_prompt(messages)
        result = self.reasoning_model.generate_content(prompt)
        return {"summary": result.text}

    @staticmethod
    def _build_intent_prompt(messages: List[dict]) -> str:
        lines = [
            "You are an assistant extracting a concise intent from an email thread."
        ]
        for m in messages[-10:]:
            sender = m.get("sender")
            subject = m.get("subject") or ""
            body = m.get("body_text") or ""
            lines.append(f"From {sender} | {subject}\n{body}")
        lines.append("Return the intent in one sentence.")
        return "\n\n".join(lines)

    @staticmethod
    def _build_summary_prompt(messages: List[dict]) -> str:
        lines = ["Summarize the following email thread in 3 bullet points:\n"]
        for m in messages[-20:]:
            sender = m.get("sender")
            subject = m.get("subject") or ""
            body = (m.get("body_text") or "").strip()
            body_short = body[:500]
            lines.append(f"- {sender} | {subject}: {body_short}")
        return "\n".join(lines)

    async def chat_with_sheet(
        self, message: str, history: List[dict], sheet_data: Optional[dict] = None
    ) -> dict:
        """
        Chat with LLM about a spreadsheet, generating Python code if needed.
        Returns response dict with clarification flags, generated code, etc.
        """
        prompt = self._build_chat_prompt(message, history, sheet_data)
        result = self.reasoning_model.generate_content(prompt)

        # Parse LLM response to extract structured info
        response_text = result.text

        # Improved clarification detection - only mark as clarification if the LLM explicitly asks a question
        # Look for question patterns, but not if it's just asking "what do you want?" after providing code
        response_lower = response_text.lower()

        # Check for clarification indicators (more sophisticated)
        has_question_mark = "?" in response_text
        has_clarification_keywords = any(
            keyword in response_lower
            for keyword in [
                "which sheet",
                "which file",
                "which column",
                "what sheet",
                "please specify",
                "please tell me",
                "could you clarify",
                "i need more information",
                "i need to know",
                "what do you mean",
                "do you want",
                "would you like",
                "which one",
            ]
        )
        has_code = (
            "```python" in response_text
            or "def " in response_text
            or "import " in response_text
        )

        # Only mark as clarification if there's a question AND no code generated
        # If code is present, it's likely a follow-up question, not a clarification request
        needs_clarification = (
            has_question_mark and has_clarification_keywords and not has_code
        )

        # Suggest execution if code is present
        suggest_execution = has_code

        # Extract code if present
        generated_code = None
        if suggest_execution:
            # Extract code block
            if "```python" in response_text:
                code_start = response_text.find("```python") + 9
                code_end = response_text.find("```", code_start)
                if code_end > code_start:
                    generated_code = response_text[code_start:code_end].strip()
            elif "def " in response_text:
                # Try to extract function-based code
                lines = response_text.split("\n")
                code_lines = []
                in_code = False
                for line in lines:
                    if line.strip().startswith("def ") or line.strip().startswith(
                        "import "
                    ):
                        in_code = True
                    if in_code:
                        code_lines.append(line)
                generated_code = "\n".join(code_lines)

        return {
            "response": response_text,
            "needs_clarification": needs_clarification,
            "clarification_question": response_text if needs_clarification else None,
            "suggest_execution": suggest_execution,
            "generated_code": generated_code,
        }

    @staticmethod
    def _build_chat_prompt(
        message: str, history: List[dict], sheet_data: Optional[dict] = None
    ) -> str:
        """Build prompt for chat with sheet context"""
        lines = [
            "You are a helpful assistant that helps users work with Google Sheets via API.",
            "The user has provided a Google Sheets URL that has been loaded and is available for you to analyze and modify.",
            "",
            "CRITICAL: This application WILL execute the Python code you generate automatically.",
            "The code you write will be executed immediately to perform the requested actions on the Google Sheet.",
            "You MUST write code that actually performs the task - the system will run it for you.",
            "",
            "CORE PRINCIPLES:",
            "- Generate executable Python code that performs the requested task.",
            "- The code WILL be executed automatically - do NOT tell the user to run it manually.",
            "- Be honest about what the code will do and report actual results.",
            "- If execution fails, explain what went wrong clearly.",
            "- If execution succeeds, confirm what was accomplished.",
            "",
            "IMPORTANT INSTRUCTIONS:",
            "- If the user's request is CLEAR and ACTIONABLE, proceed immediately with generating the appropriate Python code.",
            "- Only ask for clarification if the request is genuinely ambiguous or missing critical information.",
            "- When the user asks to add columns (like 'first name', 'last name', 'email'), assume they want:",
            "  * The first sheet in the spreadsheet (unless they specify otherwise)",
            "  * Headers in row 1 (if empty), or add after existing columns",
            "  * Common column order: First Name, Last Name, Email, Phone, Address",
            "- IMPORTANT: Always check if sheets/tabs already exist before creating new ones. Use existing sheets when available.",
            "- Handle errors gracefully: if a sheet already exists, use it instead of trying to create it again.",
            "- When adding headers, check if row 1 is empty first. If not empty, append headers as new columns.",
            "- When generating code, provide it in a ```python code block.",
            "- IMPORTANT: Use environment variables for credentials. Use 'os.getenv(\"GOOGLE_APPLICATION_CREDENTIALS\")' instead of hardcoded file paths like 'service_account.json'.",
            "- The code should use the Google Sheets API via service account credentials.",
            "- Always import 'os' at the top of the code if using environment variables.",
            "- You can use 'if __name__ == \"__main__\":' - the system will extract and execute the code inside that block automatically.",
            "- Make sure your code includes print() statements so we can see what happened.",
            "- After generating code, explain what the code does and what results to expect.",
            "",
            "Conversation history:",
        ]

        for m in history[-10:]:
            sender = m.get("sender", "user")
            msg_text = m.get("message", m.get("body_text", ""))
            lines.append(f"{sender}: {msg_text}")

        lines.append(f"\nCurrent user request: {message}")

        if sheet_data:
            lines.append("\n=== CURRENT SHEET DATA ===")
            if isinstance(sheet_data, dict):
                sheet_type = sheet_data.get("type", "unknown")
                lines.append(f"Sheet type: {sheet_type}")

                if "sheet_id" in sheet_data:
                    lines.append(f"Sheet ID: {sheet_data['sheet_id']}")
                if "title" in sheet_data:
                    lines.append(f"Spreadsheet title: {sheet_data['title']}")

                if "sheets" in sheet_data and sheet_data["sheets"]:
                    lines.append(
                        f"\nFound {len(sheet_data['sheets'])} sheet(s) in this spreadsheet:"
                    )
                    for sheet_name, sheet_info in sheet_data["sheets"].items():
                        lines.append(f"\n--- Sheet: '{sheet_name}' ---")
                        lines.append(f"  Rows: {sheet_info.get('rows', 0)}")

                        columns = sheet_info.get("columns", [])
                        if columns:
                            lines.append(
                                f"  Columns ({len(columns)}): {', '.join(str(col) for col in columns[:15])}"
                            )
                            if len(columns) > 15:
                                lines.append(
                                    f"  ... and {len(columns) - 15} more columns"
                                )
                        else:
                            lines.append("  Columns: (empty sheet)")

                        # Show sample data if available
                        data = sheet_info.get("data", [])
                        if data:
                            lines.append(
                                f"\n  Sample data (first {min(3, len(data))} rows):"
                            )
                            for i, row in enumerate(data[:3], 1):
                                lines.append(f"    Row {i}: {row}")
                        else:
                            lines.append("  Data: (empty sheet)")
                else:
                    lines.append("Note: Sheet structure loaded but no sheets found.")
            else:
                lines.append("Sheet data available but format not recognized.")
        else:
            lines.append(
                "\nNote: No sheet data was provided. The user may have provided a Google Sheets URL, but it could not be loaded."
            )

        lines.append("\n=== YOUR RESPONSE ===")
        lines.append(
            "Based on the current request and sheet data above, respond appropriately:"
        )
        lines.append(
            "- If the request is clear and actionable, generate the Python code to execute it."
        )
        lines.append("- If clarification is needed, ask a specific question.")

        return "\n".join(lines)
