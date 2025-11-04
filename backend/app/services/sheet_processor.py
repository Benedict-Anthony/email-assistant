"""Sheet processor for loading and processing Excel files and Google Sheets."""

import io
import json
import os
from typing import Any, Dict, Optional

# Lazy imports to avoid startup errors if libraries not installed
try:
    import pandas as pd
except ImportError:
    pd = None

try:
    from googleapiclient.discovery import build
    from google.oauth2 import service_account
    from googleapiclient.errors import HttpError
except ImportError:
    build = None
    service_account = None
    HttpError = None


class SheetProcessor:
    """Process Excel files and Google Sheets"""

    def __init__(self):
        self.google_credentials_path = os.getenv("GOOGLE_APPLICATION_CREDENTIALS")

    def _get_service_account_email(self) -> Optional[str]:
        """Extract service account email from credentials JSON file"""
        if not self.google_credentials_path:
            return None
        try:
            with open(self.google_credentials_path, "r") as f:
                creds_data = json.load(f)
                return creds_data.get("client_email")
        except Exception:
            return None

    async def load_excel(self, file_data: bytes) -> Dict[str, Any]:
        """Load Excel file (.xlsx/.xls) and return structured data"""
        if pd is None:
            raise RuntimeError(
                "pandas is required for Excel processing. Install with: pip install pandas openpyxl"
            )

        try:
            # Load into pandas
            df_dict = pd.read_excel(io.BytesIO(file_data), sheet_name=None)

            result = {
                "type": "excel",
                "sheets": {},
                "total_rows": 0,
            }

            for sheet_name, df in df_dict.items():
                result["sheets"][sheet_name] = {
                    "rows": len(df),
                    "columns": list(df.columns),
                    "data": df.head(100).to_dict(
                        orient="records"
                    ),  # First 100 rows for preview
                }
                result["total_rows"] += len(df)

            return result
        except Exception as e:
            raise RuntimeError(f"Failed to load Excel file: {str(e)}")

    async def load_google_sheets(self, sheet_identifier: str) -> Dict[str, Any]:
        """
        Load Google Sheets by URL or ID.
        sheet_identifier can be:
        - Sheet ID from URL: https://docs.google.com/spreadsheets/d/{SHEET_ID}/...
        - Full URL
        """
        if build is None or service_account is None:
            raise RuntimeError(
                "Google API client required. Install with: pip install google-api-python-client google-auth"
            )

        if not self.google_credentials_path:
            raise RuntimeError("GOOGLE_APPLICATION_CREDENTIALS not set")

        try:
            # Extract sheet ID from URL if needed
            sheet_id = self._extract_sheet_id(sheet_identifier)

            # Authenticate
            creds = service_account.Credentials.from_service_account_file(
                self.google_credentials_path,
                scopes=["https://www.googleapis.com/auth/spreadsheets.readonly"],
            )

            # Build service with retry configuration
            service = build("sheets", "v4", credentials=creds, cache_discovery=False)

            # Get service account email for better error messages
            service_account_email = self._get_service_account_email()

            # Get spreadsheet metadata
            try:
                spreadsheet = (
                    service.spreadsheets().get(spreadsheetId=sheet_id).execute()
                )
            except HttpError as e:
                email_info = ""
                if service_account_email:
                    email_info = f"\n\nService account email: {service_account_email}\nShare the sheet with this email address and grant at least 'Viewer' permission."

                if e.resp.status == 404:
                    raise RuntimeError(
                        f"Google Sheet not found. Please ensure:\n"
                        f"1. The sheet ID/URL is correct: {sheet_id}\n"
                        f"2. The sheet is shared with the service account email address\n"
                        f"3. The service account has 'Viewer' permission or higher{email_info}"
                    )
                elif e.resp.status == 403:
                    raise RuntimeError(
                        f"Permission denied. Please ensure:\n"
                        f"1. The sheet is shared with your service account email\n"
                        f"2. The service account has 'Viewer' permission or higher\n"
                        f"3. The Google Sheets API is enabled in your GCP project{email_info}"
                    )
                else:
                    raise RuntimeError(
                        f"Google Sheets API error ({e.resp.status}): {str(e)}{email_info}"
                    )
            except Exception as e:
                error_msg = str(e)
                if "EOF occurred in violation of protocol" in error_msg:
                    raise RuntimeError(
                        f"SSL/TLS connection error. This could be due to:\n"
                        f"1. Network connectivity issues\n"
                        f"2. Firewall/proxy blocking SSL connections\n"
                        f"3. The Google Sheet might not be accessible\n"
                        f"Try checking your network connection or accessing the sheet manually."
                    )
                elif (
                    "getaddrinfo failed" in error_msg
                    or "Name or service not known" in error_msg
                ):
                    raise RuntimeError(
                        f"Network error: Cannot reach Google Sheets API. "
                        f"Check your internet connection and firewall settings."
                    )
                else:
                    raise RuntimeError(f"Failed to load Google Sheet: {error_msg}")

            result = {
                "type": "google_sheets",
                "sheet_id": sheet_id,
                "title": spreadsheet.get("properties", {}).get("title", ""),
                "sheets": {},
                "total_rows": 0,
            }

            # Get data from all sheets
            for sheet_prop in spreadsheet.get("sheets", []):
                sheet_name = sheet_prop["properties"]["title"]
                sheet_id_range = sheet_prop["properties"]["sheetId"]

                # Get values
                try:
                    range_name = f"{sheet_name}!A1:Z1000"  # First 1000 rows
                    values = (
                        service.spreadsheets()
                        .values()
                        .get(spreadsheetId=sheet_id, range=range_name)
                        .execute()
                        .get("values", [])
                    )

                    if values:
                        headers = values[0] if len(values) > 0 else []
                        data_rows = values[1:100]  # First 100 data rows for preview

                        result["sheets"][sheet_name] = {
                            "rows": len(values) - 1 if len(values) > 1 else 0,
                            "columns": headers,
                            "data": [
                                dict(zip(headers, row[: len(headers)]))
                                for row in data_rows
                                if row
                            ],
                        }
                        result["total_rows"] += (
                            len(values) - 1 if len(values) > 1 else 0
                        )
                except HttpError as e:
                    # Log but continue with other sheets
                    print(
                        f"Warning: Could not read data from sheet '{sheet_name}': {str(e)}"
                    )
                    result["sheets"][sheet_name] = {
                        "rows": 0,
                        "columns": [],
                        "data": [],
                    }

            return result
        except RuntimeError:
            # Re-raise RuntimeError with our custom messages
            raise
        except Exception as e:
            error_msg = str(e)
            if "EOF occurred in violation of protocol" in error_msg:
                raise RuntimeError(
                    f"SSL/TLS connection error. This could be due to:\n"
                    f"1. Network connectivity issues\n"
                    f"2. Firewall/proxy blocking SSL connections\n"
                    f"3. The Google Sheet might not be accessible\n"
                    f"Try checking your network connection or accessing the sheet manually."
                )
            raise RuntimeError(f"Failed to load Google Sheet: {error_msg}")

    @staticmethod
    def _extract_sheet_id(identifier: str) -> str:
        """Extract sheet ID from URL or return as-is if already an ID"""
        if "/spreadsheets/d/" in identifier:
            # Extract ID from URL
            parts = identifier.split("/spreadsheets/d/")[1].split("/")
            return parts[0]
        return identifier
