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
        self.allowed_imports = {
            "pandas",
            "openpyxl",
            "xlrd",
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
        self, code: str, sheet_data: Optional[dict] = None, safe_mode: bool = True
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
            # When code is executed with exec(), __name__ is not '__main__', so we need to call functions directly
            import re

            # Check for if __name__ == '__main__': pattern
            if "if __name__" in modified_code:
                # Extract the indented block after if __name__ == '__main__':
                # Using a more robust pattern that handles Python indentation
                pattern = r"if\s+__name__\s*==\s*['\"]__main__['\"]\s*:\s*\n((?:    .*(?:\n|$))+)"
                match = re.search(pattern, modified_code, re.MULTILINE)

                if match:
                    # Get the indented block
                    main_block = match.group(1)
                    # Dedent the block (remove 4 spaces from each line)
                    dedented_lines = []
                    for line in main_block.split("\n"):
                        if line.startswith("    "):
                            dedented_lines.append(line[4:])
                        elif line.strip():  # Non-empty line that's not indented
                            dedented_lines.append(line)

                    # Find function calls in the main block
                    function_calls_to_add = re.findall(
                        r"^(\w+)\s*\(\)", "\n".join(dedented_lines), re.MULTILINE
                    )

                    if function_calls_to_add:
                        # Remove the if __name__ block
                        modified_code = re.sub(
                            r"if\s+__name__\s*==\s*['\"]__main__['\"]\s*:\s*\n(?:    .*(?:\n|$))+",
                            "",
                            modified_code,
                            flags=re.MULTILINE,
                        )
                        # Add direct function calls at the end
                        modified_code += (
                            "\n\n# Execute main functions (auto-generated)\n"
                        )
                        for func_name in set(
                            function_calls_to_add
                        ):  # Use set to remove duplicates
                            modified_code += f"{func_name}()\n"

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

            # Import Google API libraries if needed
            if "google" in modified_code:
                try:
                    from google.oauth2 import service_account
                    from googleapiclient.discovery import build
                    from googleapiclient.errors import HttpError

                    exec_globals["service_account"] = service_account
                    exec_globals["Credentials"] = service_account.Credentials
                    exec_globals["build"] = build
                    exec_globals["HttpError"] = HttpError
                except ImportError as e:
                    return {
                        "success": False,
                        "error": f"Google API libraries not available: {str(e)}",
                    }

            # If sheet_data provided, inject as variable
            if sheet_data:
                exec_globals["sheet_data"] = sheet_data

            with redirect_stdout(stdout_capture), redirect_stderr(stderr_capture):
                try:
                    exec(
                        compile(ast.parse(modified_code), "<string>", "exec"),
                        exec_globals,
                    )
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

                    error_output = (
                        stderr_capture.getvalue()
                        + f"\nException: {str(e)}\n{traceback.format_exc()}"
                    )

            output = stdout_capture.getvalue()
            error_output = stderr_capture.getvalue()

            return {
                "success": True,
                "output": output,
                "error": error_output if error_output else None,
                "result": exec_globals.get("result"),
            }

        except Exception as e:
            return {"success": False, "error": str(e), "type": type(e).__name__}
