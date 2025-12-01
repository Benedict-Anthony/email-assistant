"""Sheet processor for loading and processing Excel files and Google Sheets."""

import io
import json
import os
from datetime import timezone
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

    async def _get_oauth_credentials(
        self, user_email: Optional[str], db=None
    ) -> Optional[Any]:
        """
        Get OAuth2 credentials for a user email.

        Args:
            user_email: User email to get credentials for
            db: Database connection for token lookup

        Returns:
            Google Credentials object if available, None otherwise
        """
        if not user_email or db is None:
            return None

        try:
            from app.services.oauth2_service import OAuth2Service
            from google.oauth2.credentials import Credentials
            from google.auth.transport.requests import Request
            from datetime import datetime, timezone

            # Get OAuth2 tokens from database
            token_doc = await db.oauth_tokens.find_one({"user_email": user_email})
            if not token_doc:
                return None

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
                                "expiry": (
                                    creds.expiry.isoformat() if creds.expiry else None
                                ),
                                "updated_at": datetime.now(timezone.utc).isoformat(),
                            }
                        },
                    )
                except Exception:
                    # Refresh failed
                    return None

            if creds and not creds.expired:
                return creds
        except Exception:
            # OAuth2 failed
            pass

        return None

    async def load_google_sheets(
        self, sheet_identifier: str, user_email: Optional[str] = None, db=None
    ) -> Dict[str, Any]:
        """
        Load Google Sheets by URL or ID.
        sheet_identifier can be:
        - Sheet ID from URL: https://docs.google.com/spreadsheets/d/{SHEET_ID}/...
        - Full URL

        Args:
            sheet_identifier: Google Sheet URL or ID
            user_email: Optional user email for OAuth2 authentication
            db: Optional database connection for OAuth2 token lookup

        Note:
            With OAuth2 tokens, the app automatically has access to ALL Google Sheets
            owned by or shared with the user, including new sheets created in the future.
            This is because the scopes include:
            - https://www.googleapis.com/auth/spreadsheets (full access to all sheets)
            - https://www.googleapis.com/auth/drive (full access to Google Drive)
        """
        if build is None:
            raise RuntimeError(
                "Google API client required. Install with: pip install google-api-python-client google-auth"
            )

        try:
            # Extract sheet ID from URL if needed
            sheet_id = self._extract_sheet_id(sheet_identifier)

            # Try OAuth2 first if user_email is provided
            creds = None
            use_oauth2 = False

            if user_email and db is not None:
                # Get OAuth2 credentials with automatic refresh
                # This ensures we can access ALL sheets owned by or shared with the user
                creds = await self._get_oauth_credentials(
                    user_email, db, auto_refresh=True
                )
                if creds:
                    use_oauth2 = True
                try:
                    from app.services.oauth2_service import OAuth2Service
                    from google.oauth2.credentials import Credentials
                    from google.auth.transport.requests import Request
                    from datetime import datetime

                    # Get OAuth2 tokens from database
                    token_doc = await db.oauth_tokens.find_one(
                        {"user_email": user_email}
                    )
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
                                            "expiry": (
                                                creds.expiry.isoformat()
                                                if creds.expiry
                                                else None
                                            ),
                                            "updated_at": datetime.now(
                                                timezone.utc
                                            ).isoformat(),
                                        }
                                    },
                                )
                            except Exception:
                                # Refresh failed, fall back to service account
                                creds = None

                        if creds and not creds.expired:
                            use_oauth2 = True
                except Exception:
                    # OAuth2 failed, fall back to service account
                    creds = None
                    use_oauth2 = False

            # Fall back to service account if OAuth2 not available
            if not use_oauth2:
                if service_account is None:
                    raise RuntimeError(
                        "Google API client required. Install with: pip install google-api-python-client google-auth"
                    )

                if not self.google_credentials_path:
                    raise RuntimeError(
                        "GOOGLE_APPLICATION_CREDENTIALS not set and no OAuth2 tokens available. "
                        "Please connect your Google account via OAuth2 or set up service account credentials."
                    )

                # Authenticate with service account
                creds = service_account.Credentials.from_service_account_file(
                    self.google_credentials_path,
                    scopes=["https://www.googleapis.com/auth/spreadsheets.readonly"],
                )

            # Build service with retry configuration
            service = build("sheets", "v4", credentials=creds, cache_discovery=False)

            # Get service account email for better error messages (only if using service account)
            service_account_email = None
            if not use_oauth2:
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

    async def check_sheet_access(
        self, sheet_identifier: str, user_email: Optional[str] = None, db=None
    ) -> Dict[str, Any]:
        """
        Check if we have access to a Google Sheet without loading full data.
        Returns access status, error details, and instructions.

        Returns:
            {
                "has_access": bool,
                "error_type": Optional[str],  # "permission_denied", "not_found", "oauth_required", etc.
                "error_message": Optional[str],
                "service_account_email": Optional[str],
                "instructions": Optional[str],
                "sheet_id": str
            }
        """
        if build is None:
            return {
                "has_access": False,
                "error_type": "api_not_available",
                "error_message": "Google API client not available",
                "service_account_email": None,
                "instructions": None,
                "sheet_id": None,
            }

        try:
            sheet_id = self._extract_sheet_id(sheet_identifier)

            # Try OAuth2 first if user_email is provided
            creds = None
            use_oauth2 = False

            if user_email and db is not None:
                try:
                    from app.services.oauth2_service import OAuth2Service
                    from google.oauth2.credentials import Credentials
                    from google.auth.transport.requests import Request
                    from datetime import datetime

                    token_doc = await db.oauth_tokens.find_one(
                        {"user_email": user_email}
                    )
                    if token_doc:
                        oauth2_service = OAuth2Service()
                        creds = oauth2_service.get_credentials_from_dict(token_doc)

                        if creds.expired and creds.refresh_token:
                            try:
                                creds.refresh(Request())
                                await db.oauth_tokens.update_one(
                                    {"user_email": user_email},
                                    {
                                        "$set": {
                                            "access_token": creds.token,
                                            "expiry": (
                                                creds.expiry.isoformat()
                                                if creds.expiry
                                                else None
                                            ),
                                            "updated_at": datetime.now(
                                                timezone.utc
                                            ).isoformat(),
                                        }
                                    },
                                )
                            except Exception:
                                creds = None

                        if creds and not creds.expired:
                            use_oauth2 = True
                except Exception:
                    creds = None
                    use_oauth2 = False

            # Fall back to service account if OAuth2 not available
            if not use_oauth2:
                if service_account is None:
                    return {
                        "has_access": False,
                        "error_type": "api_not_available",
                        "error_message": "Google API client not available",
                        "service_account_email": None,
                        "instructions": "Please install google-api-python-client and google-auth",
                        "sheet_id": sheet_id,
                    }

                if not self.google_credentials_path:
                    return {
                        "has_access": False,
                        "error_type": "oauth_required",
                        "error_message": "No service account credentials and no OAuth2 tokens",
                        "service_account_email": None,
                        "instructions": "Please connect your Google account via OAuth2",
                        "sheet_id": sheet_id,
                    }

                creds = service_account.Credentials.from_service_account_file(
                    self.google_credentials_path,
                    scopes=["https://www.googleapis.com/auth/spreadsheets.readonly"],
                )

            # Build service
            service = build("sheets", "v4", credentials=creds, cache_discovery=False)
            
            # Always try to get service account email (useful for instructions even if using OAuth2)
            service_account_email = self._get_service_account_email()
            
            # If OAuth2 is being used and we have a service account email, we can provide it as an alternative
            # This helps users who might prefer to share with service account instead of connecting OAuth2

            # Try to access the sheet (minimal request)
            try:
                spreadsheet = (
                    service.spreadsheets().get(spreadsheetId=sheet_id).execute()
                )
                return {
                    "has_access": True,
                    "error_type": None,
                    "error_message": None,
                    "service_account_email": service_account_email,
                    "instructions": None,
                    "sheet_id": sheet_id,
                    "sheet_title": spreadsheet.get("properties", {}).get("title", ""),
                }
            except HttpError as e:
                error_type = None
                instructions = None

                if e.resp.status == 404:
                    error_type = "not_found"
                    instructions = (
                        f"The Google Sheet with ID '{sheet_id}' was not found. "
                        "Please check that the URL is correct and the sheet exists."
                    )
                elif e.resp.status == 403:
                    error_type = "permission_denied"
                    if use_oauth2:
                        if service_account_email:
                            instructions = (
                                "You need to grant access to this Google Sheet. "
                                f"You can either:\n"
                                "1. Share the sheet with your Google account (if connected via OAuth2), OR\n"
                                f"2. Share the sheet with the service account email: {service_account_email}\n\n"
                                f"To share with the service account:\n"
                                "1. Open your Google Sheet\n"
                                "2. Click the 'Share' button (top right)\n"
                                f"3. Add '{service_account_email}' as a viewer or editor\n"
                                "4. Click 'Send'\n"
                                "5. Once shared, let me know and I'll try accessing it again!"
                            )
                        else:
                            instructions = (
                                "You need to grant access to this Google Sheet. "
                                "Please share the sheet with your Google account or ensure your OAuth2 permissions include access to this sheet."
                            )
                    else:
                        if service_account_email:
                            instructions = (
                                f"Please share the Google Sheet with this email address: {service_account_email}\n\n"
                                "Steps to grant access:\n"
                                "1. Open your Google Sheet\n"
                                "2. Click the 'Share' button (top right)\n"
                                f"3. Add '{service_account_email}' as a viewer or editor\n"
                                "4. Click 'Send'\n"
                                "5. Once shared, let me know and I'll try accessing it again!"
                            )
                        else:
                            instructions = (
                                "Access to the Google Sheet is required. "
                                "Please share the sheet or check your sharing settings."
                            )
                else:
                    error_type = "api_error"
                    instructions = f"Google Sheets API error ({e.resp.status}). Please try again later."

                return {
                    "has_access": False,
                    "error_type": error_type,
                    "error_message": str(e),
                    "service_account_email": service_account_email,
                    "instructions": instructions,
                    "sheet_id": sheet_id,
                }
            except Exception as e:
                return {
                    "has_access": False,
                    "error_type": "unknown_error",
                    "error_message": str(e),
                    "service_account_email": service_account_email,
                    "instructions": "An unexpected error occurred. Please try again.",
                    "sheet_id": sheet_id,
                }

        except Exception as e:
            return {
                "has_access": False,
                "error_type": "unknown_error",
                "error_message": str(e),
                "service_account_email": None,
                "instructions": "An error occurred while checking access.",
                "sheet_id": None,
            }

    @staticmethod
    def _extract_sheet_id(identifier: str) -> str:
        """Extract sheet ID from URL or return as-is if already an ID"""
        if "/spreadsheets/d/" in identifier:
            # Extract ID from URL
            parts = identifier.split("/spreadsheets/d/")[1].split("/")
            return parts[0]
        return identifier
