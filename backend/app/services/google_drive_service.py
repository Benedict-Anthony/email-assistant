"""Google Drive service for listing and accessing user's Google Sheets."""

import os
from typing import Any, Dict, List, Optional

try:
    from googleapiclient.discovery import build
    from googleapiclient.errors import HttpError
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
except ImportError:
    build = None
    HttpError = None
    Credentials = None
    Request = None


class GoogleDriveService:
    """Service for accessing Google Drive and Sheets using OAuth2 credentials."""

    def __init__(self):
        if build is None:
            raise RuntimeError(
                "Google API client required. Install with: pip install google-api-python-client google-auth"
            )

    async def get_credentials(
        self, user_email: str, db=None, auto_refresh: bool = True
    ) -> Optional[Credentials]:
        """
        Get OAuth2 credentials for a user, automatically refreshing if expired.

        Args:
            user_email: User email to get credentials for
            db: Database connection for token lookup
            auto_refresh: Automatically refresh expired tokens

        Returns:
            Google Credentials object if available, None otherwise
        """
        if db is None:
            return None

        try:
            from app.services.oauth2_service import OAuth2Service
            from datetime import datetime, timezone

            # Get OAuth2 tokens from database
            token_doc = await db.oauth_tokens.find_one({"user_email": user_email})
            if not token_doc:
                return None

            oauth2_service = OAuth2Service()
            creds = oauth2_service.get_credentials_from_dict(token_doc)

            # Automatically refresh if expired
            if auto_refresh and creds.expired and creds.refresh_token:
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
                except Exception as e:
                    # Refresh failed - token may be invalid
                    import logging
                    logger = logging.getLogger(__name__)
                    logger.error(f"Failed to refresh token for {user_email}: {str(e)}")
                    return None

            if creds and (not creds.expired or not auto_refresh):
                return creds
        except Exception as e:
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"Error getting credentials for {user_email}: {str(e)}")
            return None

        return None

    async def list_user_sheets(
        self, user_email: str, db=None, include_shared: bool = True
    ) -> List[Dict[str, Any]]:
        """
        List all Google Sheets owned by or shared with the user.

        Args:
            user_email: User email to get sheets for
            db: Database connection for token lookup
            include_shared: Include sheets shared with the user

        Returns:
            List of sheet metadata dictionaries
        """
        creds = await self.get_credentials(user_email, db)
        if not creds:
            raise RuntimeError(
                f"No valid OAuth2 credentials found for {user_email}. "
                "Please connect your Google account via OAuth2."
            )

        try:
            # Build Drive service
            drive_service = build("drive", "v3", credentials=creds, cache_discovery=False)

            # Query for Google Sheets files
            query = "mimeType='application/vnd.google-apps.spreadsheet'"
            if not include_shared:
                query += " and 'me' in owners"

            sheets = []
            page_token = None

            while True:
                try:
                    results = (
                        drive_service.files()
                        .list(
                            q=query,
                            pageSize=100,
                            fields="nextPageToken, files(id, name, mimeType, createdTime, modifiedTime, owners, shared, webViewLink)",
                            pageToken=page_token,
                        )
                        .execute()
                    )

                    items = results.get("files", [])
                    for item in items:
                        sheets.append(
                            {
                                "id": item.get("id"),
                                "name": item.get("name"),
                                "url": f"https://docs.google.com/spreadsheets/d/{item.get('id')}",
                                "created_time": item.get("createdTime"),
                                "modified_time": item.get("modifiedTime"),
                                "owners": item.get("owners", []),
                                "shared": item.get("shared", False),
                                "web_view_link": item.get("webViewLink"),
                            }
                        )

                    page_token = results.get("nextPageToken")
                    if not page_token:
                        break

                except HttpError as e:
                    if e.resp.status == 403:
                        raise RuntimeError(
                            f"Permission denied. Please ensure the Drive API is enabled "
                            f"and you have granted the necessary permissions."
                        )
                    raise RuntimeError(f"Error listing sheets: {str(e)}")

            return sheets

        except Exception as e:
            raise RuntimeError(f"Error accessing Google Drive: {str(e)}")

    async def get_sheet_by_id(
        self, sheet_id: str, user_email: str, db=None
    ) -> Dict[str, Any]:
        """
        Get metadata for a specific Google Sheet by ID.

        Args:
            sheet_id: Google Sheet ID
            user_email: User email to authenticate as
            db: Database connection for token lookup

        Returns:
            Sheet metadata dictionary
        """
        creds = await self.get_credentials(user_email, db)
        if not creds:
            raise RuntimeError(
                f"No valid OAuth2 credentials found for {user_email}. "
                "Please connect your Google account via OAuth2."
            )

        try:
            # Build Drive service
            drive_service = build("drive", "v3", credentials=creds, cache_discovery=False)

            # Get file metadata
            file = (
                drive_service.files()
                .get(
                    fileId=sheet_id,
                    fields="id, name, mimeType, createdTime, modifiedTime, owners, shared, webViewLink",
                )
                .execute()
            )

            return {
                "id": file.get("id"),
                "name": file.get("name"),
                "url": f"https://docs.google.com/spreadsheets/d/{file.get('id')}",
                "created_time": file.get("createdTime"),
                "modified_time": file.get("modifiedTime"),
                "owners": file.get("owners", []),
                "shared": file.get("shared", False),
                "web_view_link": file.get("webViewLink"),
            }

        except HttpError as e:
            if e.resp.status == 404:
                raise RuntimeError(f"Google Sheet not found: {sheet_id}")
            elif e.resp.status == 403:
                raise RuntimeError(
                    f"Permission denied. You may not have access to this sheet."
                )
            raise RuntimeError(f"Error accessing Google Sheet: {str(e)}")

    async def check_sheet_access(
        self, sheet_id: str, user_email: str, db=None
    ) -> Dict[str, Any]:
        """
        Check if the user has access to a specific Google Sheet.

        Args:
            sheet_id: Google Sheet ID
            user_email: User email to check access for
            db: Database connection for token lookup

        Returns:
            Dictionary with access information
        """
        try:
            sheet_info = await self.get_sheet_by_id(sheet_id, user_email, db)
            return {
                "has_access": True,
                "sheet_id": sheet_id,
                "sheet_name": sheet_info.get("name"),
                "url": sheet_info.get("url"),
            }
        except RuntimeError as e:
            error_msg = str(e)
            if "not found" in error_msg.lower():
                return {
                    "has_access": False,
                    "sheet_id": sheet_id,
                    "error": "Sheet not found",
                    "message": error_msg,
                }
            elif "permission denied" in error_msg.lower():
                return {
                    "has_access": False,
                    "sheet_id": sheet_id,
                    "error": "Permission denied",
                    "message": error_msg,
                }
            else:
                return {
                    "has_access": False,
                    "sheet_id": sheet_id,
                    "error": "Access check failed",
                    "message": error_msg,
                }



