"""LLM engine using Google Vertex AI Gemini for chat and reasoning."""

import json
import os
import re
from typing import Any, Dict, List, Optional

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
        response_text = result.text or ""

        parsed = self._parse_structured_response(response_text)

        if parsed:
            action = str(parsed.get("action", "respond")).lower()
            assistant_message = parsed.get("assistant_message") or parsed.get("message")
            clarification_question = parsed.get("clarification_question")
            plan = parsed.get("plan")

            if isinstance(plan, str):
                plan = [plan]
            elif isinstance(plan, list):
                plan = [str(step) for step in plan if step]
            else:
                plan = None

            generated_code = parsed.get("code")
            if generated_code:
                generated_code = str(generated_code).strip()

            assistant_message = (
                str(assistant_message).strip()
                if assistant_message
                else response_text.strip()
            )

            return {
                "action": action,
                "response": assistant_message,
                "needs_clarification": action == "clarify",
                "clarification_question": clarification_question,
                "suggest_execution": action == "execute" and bool(generated_code),
                "generated_code": generated_code,
                "plan": plan,
                "raw_response": response_text,
            }

        # Fallback: treat as plain response
        cleaned_text = response_text.strip()
        return {
            "action": "respond",
            "response": cleaned_text,
            "needs_clarification": False,
            "clarification_question": None,
            "suggest_execution": False,
            "generated_code": None,
            "plan": None,
            "raw_response": response_text,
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

        lines.extend(
            [
                "",
                "RESPONSE FORMAT:",
                "Return your answer strictly as valid JSON (no extra text) with the following structure:",
                "{",
                '  "action": "execute" | "clarify" | "respond",',
                '  "assistant_message": "Short friendly message that will be shown to the user.",',
                '  "clarification_question": "Only include if action is clarify.",',
                '  "plan": ["Step 1", "Step 2", "Step 3"],',
                '  "code": "Python code to execute when action is execute. Do NOT include this code inside assistant_message.",',
                '  "notes": "Optional internal notes."',
                "}",
                "",
                "RULES:",
                "- Never include Python code or pseudo-code inside 'assistant_message'.",
                "- Only provide 'code' when action is 'execute'.",
                "- If the request is ambiguous, set action to 'clarify', ask a specific question, and leave 'code' empty.",
                "- Always provide an 'assistant_message' that clearly communicates next steps or completion status.",
                "- When providing a plan, return a concise JSON array of steps describing what you will do.",
                "- The system automatically executes any code you provide; do not tell the user to run it.",
                "- Output only the JSON object—no markdown code fences or additional commentary.",
            ]
        )

        return "\n".join(lines)

    @staticmethod
    def _parse_structured_response(response_text: str) -> Optional[Dict[str, Any]]:
        """Extract and parse JSON content from the LLM response."""

        if not response_text:
            return None

        candidates = []

        json_block_pattern = re.compile(r"```(?:json)?\s*(\{.*?\})\s*```", re.DOTALL)
        for match in json_block_pattern.finditer(response_text):
            candidates.append(match.group(1))

        brace_pattern = re.compile(r"\{.*\}", re.DOTALL)
        match = brace_pattern.search(response_text)
        if match:
            candidates.append(match.group(0))

        candidates.append(response_text.strip())

        for candidate in candidates:
            try:
                return json.loads(candidate)
            except json.JSONDecodeError:
                continue

        return None
