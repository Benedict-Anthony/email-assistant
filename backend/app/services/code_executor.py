"""Safe code execution for LLM-generated Python code with validation and preview."""

import ast
import io
import sys
from contextlib import redirect_stderr, redirect_stdout
from typing import Any, Dict, Optional, Tuple


class CodeExecutor:
    """
    Safe code execution for LLM-generated Python code.
    Generates previews/diffs before execution.
    """

    def __init__(self):
        # Allowed imports for sheet manipulation
        # Note: Only Google Sheets API via googleapiclient is allowed, not gspread or pandas
        self.allowed_imports = {
            "json",
            "csv",
            "math",
            "datetime",
            "re",
            "collections",
            "google",  # Allow google.* imports for Google Sheets API
            "googleapiclient",
            "google.oauth2",
            "google.auth",
            "os",  # Allow os for environment variables
        }

    def validate_code(self, code: str) -> Tuple[bool, Optional[str]]:
        """
        Validate code syntax and check for dangerous operations.
        Returns (is_valid, error_message)
        """
        try:
            # Parse AST to check syntax and scan for dangerous operations
            tree = ast.parse(code)

            # Check for dangerous operations
            for node in ast.walk(tree):
                # Block file system operations
                if isinstance(node, ast.Call):
                    if isinstance(node.func, ast.Name):
                        if node.func.id in ["open", "eval", "exec", "__import__"]:
                            return (
                                False,
                                f"Dangerous operation detected: {node.func.id}",
                            )

                # Block system operations
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        if alias.name.split(".")[0] not in self.allowed_imports:
                            return False, f"Import not allowed: {alias.name}"

                if isinstance(node, ast.ImportFrom):
                    if (
                        node.module
                        and node.module.split(".")[0] not in self.allowed_imports
                    ):
                        return False, f"Import not allowed: from {node.module}"

            return True, None
        except SyntaxError as e:
            return False, f"Syntax error: {str(e)}"
        except Exception as e:
            return False, f"Code validation error: {str(e)}"

    async def generate_preview(
        self, code: str, sheet_data: Optional[dict] = None
    ) -> Dict[str, Any]:
        """
        Generate a preview/diff of what the code will do without executing it.
        Returns dict with before/after preview.
        """
        is_valid, error = self.validate_code(code)
        if not is_valid:
            return {"error": error, "preview_available": False}

        # Analyze code to predict changes
        preview = {
            "preview_available": True,
            "code_valid": True,
            "predicted_operations": [],
            "affected_sheets": [],
            "estimated_rows_affected": 0,
        }

        try:
            tree = ast.parse(code)
            for node in ast.walk(tree):
                # Look for common pandas/sheet operations
                if isinstance(node, ast.Call):
                    if isinstance(node.func, ast.Attribute):
                        func_name = node.func.attr
                        if func_name in ["update", "write", "append", "drop", "fillna"]:
                            preview["predicted_operations"].append(func_name)

            # Simple heuristic: if code modifies data, estimate impact
            if any(op in str(code) for op in ["=", "update", "append", "fill"]):
                preview["estimated_rows_affected"] = "unknown"
                if sheet_data and "total_rows" in sheet_data:
                    preview["estimated_rows_affected"] = (
                        f"up to {sheet_data['total_rows']}"
                    )

            # Extract sheet names mentioned in code
            if sheet_data and "sheets" in sheet_data:
                for sheet_name in sheet_data["sheets"].keys():
                    if sheet_name.lower() in code.lower():
                        preview["affected_sheets"].append(sheet_name)

        except Exception as e:
            preview["error"] = f"Preview generation error: {str(e)}"

        return preview

    async def execute_code(
        self,
        code: str,
        sheet_data: Optional[dict] = None,
        safe_mode: bool = True,
        user_email: Optional[str] = None,
        db=None,
    ) -> Dict[str, Any]:
        """
        Execute LLM-generated code safely.
        safe_mode=True: Validate and restrict operations
        Returns execution results or error
        """
        import os

        if safe_mode:
            is_valid, error = self.validate_code(code)
            if not is_valid:
                return {"success": False, "error": error}

        try:
            # Modify code to use environment variables for Google credentials
            # Replace hardcoded service account file paths with GOOGLE_APPLICATION_CREDENTIALS
            modified_code = code
            if "SERVICE_ACCOUNT_FILE" in code or "service_account.json" in code:
                # Replace hardcoded paths with environment variable
                modified_code = modified_code.replace(
                    "SERVICE_ACCOUNT_FILE = 'service_account.json'",
                    "SERVICE_ACCOUNT_FILE = os.getenv('GOOGLE_APPLICATION_CREDENTIALS')",
                )
                modified_code = modified_code.replace(
                    "'service_account.json'",
                    "os.getenv('GOOGLE_APPLICATION_CREDENTIALS')",
                )
                if "from google.oauth2.service_account import Credentials" in code:
                    # Ensure os is imported if using environment variables
                    if "import os" not in code and "from os import" not in code:
                        modified_code = "import os\n" + modified_code

            # Handle `if __name__ == '__main__':` pattern - execute the code inside the block
            # When code is executed with exec(), __name__ is not '__main__', so we need to execute the block directly
            import re
            import textwrap

            # Check for if __name__ == '__main__': pattern
            if "if __name__" in modified_code:
                # More robust pattern to extract the main block
                # This handles various quote styles and indentation
                # Pattern matches: if __name__ == '__main__': followed by indented block
                # Use DOTALL to match across newlines properly
                pattern = r"if\s+__name__\s*==\s*['\"]__main__['\"]\s*:\s*\n((?:[ \t]+.*(?:\n|$))+)"
                match = re.search(pattern, modified_code, re.MULTILINE | re.DOTALL)

                if match:
                    # Get the full match to remove it completely
                    full_match = match.group(0)
                    main_block = match.group(1)

                    # Extract all lines from the main block
                    main_lines = []
                    for line in main_block.split("\n"):
                        if line.strip():  # Non-empty line
                            main_lines.append(line)

                    # Find function calls and variable assignments in the main block
                    function_calls = []
                    variable_assignments = []
                    other_lines = []

                    for line in main_lines:
                        cleaned = line.strip()
                        if not cleaned or cleaned.startswith("#"):
                            continue

                        # Find function calls like add_mock_data(SPREADSHEET_ID, SHEET_NAME)
                        # This pattern matches function calls with or without parameters
                        func_match = re.search(r"(\w+)\s*\([^)]*\)", cleaned)
                        if func_match:
                            function_calls.append(cleaned)
                        # Find variable assignments like SPREADSHEET_ID = '...'
                        elif re.search(r"^([A-Z_][A-Z0-9_]*)\s*=\s*", cleaned):
                            variable_assignments.append(cleaned)
                        else:
                            # Other executable lines
                            other_lines.append(cleaned)

                    # Remove the ENTIRE if __name__ block (including the if statement and all indented content)
                    # Use the full match to ensure complete removal
                    # Escape special regex characters in the full_match for safe replacement
                    escaped_match = re.escape(full_match)
                    modified_code = re.sub(escaped_match, "", modified_code, count=1)

                    # Also check if there are any function calls from the main block that might be left in the code
                    # and remove them to avoid duplicates (in case the regex didn't catch everything)
                    for func_call in function_calls:
                        # Remove any standalone function calls that match (to avoid duplicates)
                        # Only remove if it's a standalone line (not part of another statement)
                        pattern = rf"^\s*{re.escape(func_call)}\s*$"
                        modified_code = re.sub(
                            pattern, "", modified_code, flags=re.MULTILINE
                        )

                    # Add the main block code directly (without the if statement)
                    if main_lines:
                        modified_code += "\n\n# Execute main block (auto-generated from if __name__ == '__main__')\n"
                        # First, add variable assignments (these need to be executed first)
                        # These MUST be defined before function calls
                        for var_line in variable_assignments:
                            modified_code += var_line + "\n"

                        # Then add other executable lines
                        for other_line in other_lines:
                            modified_code += other_line + "\n"

                        # Finally add function calls (these execute the actual work)
                        # These MUST come after variable assignments
                        for func_line in function_calls:
                            modified_code += func_line + "\n"

                        # Verify we have the right order
                        if variable_assignments and function_calls:
                            modified_code += "\n# Note: Variables defined above, function called above\n"

            # Capture stdout/stderr
            stdout_capture = io.StringIO()
            stderr_capture = io.StringIO()

            # Prepare execution context
            exec_globals = {
                "__builtins__": __builtins__,
                "os": os,
                "pd": None,  # Will be imported if needed
            }

            # Import pandas if needed
            if "pandas" in modified_code or "pd." in modified_code:
                import pandas as pd

                exec_globals["pd"] = pd

            # Always import Google API libraries if sheet_data is provided (we'll need them for sheet operations)
            # Also check if code mentions google or sheets operations
            if sheet_data or "google" in modified_code.lower() or "sheet" in modified_code.lower():
                try:
                    from google.oauth2 import service_account
                    from googleapiclient.discovery import build
                    from googleapiclient.errors import HttpError

                    exec_globals["service_account"] = service_account
                    exec_globals["Credentials"] = service_account.Credentials
                    exec_globals["build"] = build
                    exec_globals["HttpError"] = HttpError
                    
                    # Provide a helper function to get authenticated service with write permissions
                    # This is ALWAYS available when sheet_data is provided
                    # It will use OAuth2 if available, otherwise fall back to service account
                    async def get_sheets_service_async():
                        """Get authenticated Google Sheets service with write permissions"""
                        # Try OAuth2 first if user_email is provided
                        if user_email and db is not None:
                            try:
                                from app.services.oauth2_service import OAuth2Service
                                from google.oauth2.credentials import Credentials
                                from google.auth.transport.requests import Request
                                from datetime import datetime, timezone

                                # Get OAuth2 tokens from database
                                token_doc = await db.oauth_tokens.find_one({"user_email": user_email})
                                if token_doc:
                                    oauth2_service = OAuth2Service()
                                    creds = oauth2_service.get_credentials_from_dict(token_doc)

                                    # Check if token is expired and refresh if needed
                                    if creds.expired and creds.refresh_token:
                                        try:
                                            creds.refresh(Request())
                                            # Update token in database
                                            await db.oauth_tokens.update_one(
                                                {"user_email": user_email},
                                                {
                                                    "$set": {
                                                        "access_token": creds.token,
                                                        "expiry": creds.expiry.isoformat() if creds.expiry else None,
                                                        "updated_at": datetime.now(timezone.utc).isoformat(),
                                                    }
                                                },
                                            )
                                        except Exception:
                                            # Refresh failed, fall back to service account
                                            creds = None

                                    if creds and not creds.expired:
                                        return build("sheets", "v4", credentials=creds, cache_discovery=False)
                            except Exception:
                                # OAuth2 failed, fall back to service account
                                pass

                        # Fall back to service account
                        creds_path = os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
                        if not creds_path:
                            raise ValueError("GOOGLE_APPLICATION_CREDENTIALS not set and no OAuth2 tokens available")
                        
                        # Use write scope for editing sheets
                        creds = service_account.Credentials.from_service_account_file(
                            creds_path,
                            scopes=["https://www.googleapis.com/auth/spreadsheets"],
                        )
                        return build("sheets", "v4", credentials=creds, cache_discovery=False)

                    # Create get_sheets_service function
                    # OAuth2 credentials are pre-loaded and passed via exec_globals if available
                    def get_sheets_service():
                        """Get authenticated Google Sheets service with write permissions"""
                        # Check if OAuth2 credentials are available in the execution context
                        if "oauth2_credentials" in exec_globals:
                            creds = exec_globals["oauth2_credentials"]
                            if creds and not creds.expired:
                                return build("sheets", "v4", credentials=creds, cache_discovery=False)

                        # Fall back to service account
                        creds_path = os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
                        if not creds_path:
                            raise ValueError("GOOGLE_APPLICATION_CREDENTIALS not set and no OAuth2 tokens available")
                        
                        # Use write scope for editing sheets
                        creds = service_account.Credentials.from_service_account_file(
                            creds_path,
                            scopes=["https://www.googleapis.com/auth/spreadsheets"],
                        )
                        return build("sheets", "v4", credentials=creds, cache_discovery=False)
                    
                    exec_globals["get_sheets_service"] = get_sheets_service
                except ImportError as e:
                    return {
                        "success": False,
                        "error": f"Google API libraries not available: {str(e)}",
                    }

            # If sheet_data provided, inject as variable
            # ALWAYS inject sheet_data if it's provided, even if None (so code can check for it)
            if sheet_data is not None:
                exec_globals["sheet_data"] = sheet_data
                # Also provide spreadsheet_id as a convenience variable
                exec_globals["SPREADSHEET_ID"] = sheet_data.get("sheet_id", "") if sheet_data else ""
            else:
                # Even if sheet_data is None, provide it so code can check for it
                # This prevents "name 'sheet_data' is not defined" errors
                exec_globals["sheet_data"] = None
                exec_globals["SPREADSHEET_ID"] = ""
                
                # Try to load OAuth2 credentials if user_email is provided
                if user_email and db is not None:
                    try:
                        import asyncio
                        from app.services.oauth2_service import OAuth2Service
                        from google.oauth2.credentials import Credentials
                        from google.auth.transport.requests import Request
                        from datetime import datetime, timezone

                        # Get OAuth2 tokens from database
                        try:
                            loop = asyncio.get_event_loop()
                        except RuntimeError:
                            loop = asyncio.new_event_loop()
                            asyncio.set_event_loop(loop)

                        token_doc = loop.run_until_complete(
                            db.oauth_tokens.find_one({"user_email": user_email})
                        )
                        if token_doc:
                            oauth2_service = OAuth2Service()
                            oauth2_creds = oauth2_service.get_credentials_from_dict(token_doc)

                            # Check if token is expired and refresh if needed
                            if oauth2_creds.expired and oauth2_creds.refresh_token:
                                try:
                                    oauth2_creds.refresh(Request())
                                    # Update token in database
                                    loop.run_until_complete(
                                        db.oauth_tokens.update_one(
                                            {"user_email": user_email},
                                            {
                                                "$set": {
                                                    "access_token": oauth2_creds.token,
                                                    "expiry": oauth2_creds.expiry.isoformat() if oauth2_creds.expiry else None,
                                                    "updated_at": datetime.now(timezone.utc).isoformat(),
                                                }
                                            },
                                        )
                                    )
                                except Exception:
                                    # Refresh failed, don't use OAuth2
                                    oauth2_creds = None

                            if oauth2_creds and not oauth2_creds.expired:
                                exec_globals["oauth2_credentials"] = oauth2_creds
                    except Exception:
                        # OAuth2 failed, will fall back to service account
                        pass
                
                # Ensure get_sheets_service is available even if google wasn't in the code
                if "get_sheets_service" not in exec_globals:
                    try:
                        from google.oauth2 import service_account
                        from googleapiclient.discovery import build
                        
                        # Use the same get_sheets_service function defined above
                        # (It's already in exec_globals from the previous block)
                        exec_globals["service_account"] = service_account
                        exec_globals["build"] = build
                    except ImportError:
                        pass  # Will be caught by validation

            # Ensure GOOGLE_APPLICATION_CREDENTIALS is available in the execution context
            # This is critical for Google Sheets API operations
            import os

            # Make os.getenv available in the execution context
            exec_globals["os"] = os

            # Also set GOOGLE_APPLICATION_CREDENTIALS if it exists
            if "GOOGLE_APPLICATION_CREDENTIALS" in os.environ:
                exec_globals["GOOGLE_APPLICATION_CREDENTIALS"] = os.environ[
                    "GOOGLE_APPLICATION_CREDENTIALS"
                ]

            with redirect_stdout(stdout_capture), redirect_stderr(stderr_capture):
                execution_exception = None
                try:
                    # Execute the code
                    code_obj = compile(ast.parse(modified_code), "<string>", "exec")
                    exec(code_obj, exec_globals)
                    # Force flush any buffered output
                    import sys

                    sys.stdout.flush()
                    sys.stderr.flush()

                    # Also check if there are any uncaught exceptions in the execution context
                    if "_execution_error" in exec_globals:
                        raise Exception(exec_globals["_execution_error"])
                except SyntaxError as e:
                    # If there's a syntax error, it might be due to our modifications
                    # Return detailed error
                    return {
                        "success": False,
                        "error": f"Syntax error in modified code: {str(e)}",
                        "modified_code_snippet": (
                            modified_code[:500]
                            if len(modified_code) > 500
                            else modified_code
                        ),
                    }
                except Exception as e:
                    # Capture the exception but continue to get stdout/stderr
                    import traceback

                    execution_exception = e
                    error_output = (
                        stderr_capture.getvalue()
                        + f"\nException: {str(e)}\n{traceback.format_exc()}"
                    )
                    # Store the error for later processing
                    exec_globals["_execution_error"] = error_output

            output = stdout_capture.getvalue()
            error_output = stderr_capture.getvalue()

            # Check if there was an execution error stored
            execution_error = exec_globals.get("_execution_error")
            if execution_error:
                error_output = execution_error

            # Determine if execution was actually successful
            # If there's stderr output, it might indicate a problem
            has_errors = bool(error_output and error_output.strip())

            # Check if any exceptions were raised during execution
            execution_successful = not has_errors and execution_exception is None

            # If execution succeeded but there's no output, investigate
            # This might indicate the code executed but didn't produce output
            if execution_successful and not output and not error_output:
                # Check if the code actually did something by looking for function definitions
                # If there are functions but no output, they might not have been called
                has_functions = "def " in modified_code
                has_function_calls = bool(re.search(r"\w+\s*\([^)]*\)", modified_code))

                if has_functions and has_function_calls:
                    # There are functions and function calls but no output
                    # This suggests the function might have been called but produced no output
                    # or there was a silent error (e.g., early return, exception caught inside function)
                    # We'll mark it as an error since we can't verify it worked
                    error_output = (
                        "Warning: Code executed but no output was captured. "
                        "This could mean:\n"
                        "- The function ran but produced no output\n"
                        "- An error occurred inside the function that was caught\n"
                        "- The function returned early without executing\n"
                        "Please check your Google Sheet to verify if changes were applied."
                    )
                    has_errors = True
                    execution_successful = False
                elif has_functions and not has_function_calls:
                    # Functions defined but not called
                    error_output = "Error: Functions were defined but not called. The code may not have executed the main block correctly."
                    has_errors = True
                    execution_successful = False

            return {
                "success": execution_successful,
                "output": output.strip() if output and output.strip() else None,
                "error": (
                    error_output.strip()
                    if has_errors and error_output.strip()
                    else None
                ),
                "result": exec_globals.get("result"),
                "warnings": (
                    error_output.strip()
                    if error_output and not has_errors and error_output.strip()
                    else None
                ),
                "executed_code_preview": (
                    modified_code[-500:] if len(modified_code) > 500 else modified_code
                ),  # Last 500 chars for debugging
            }

        except SyntaxError as e:
            return {
                "success": False,
                "error": f"Syntax error in code: {str(e)}",
                "type": "SyntaxError",
                "line": getattr(e, "lineno", None),
                "details": f"Invalid Python syntax at line {getattr(e, 'lineno', 'unknown')}",
            }
        except Exception as e:
            import traceback

            return {
                "success": False,
                "error": f"Execution error: {str(e)}",
                "type": type(e).__name__,
                "details": traceback.format_exc(),
            }
