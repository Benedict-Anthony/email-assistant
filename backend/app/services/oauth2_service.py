"""OAuth2 service for Google Sheets authentication."""

import json
import os
from datetime import datetime, timezone
from typing import Dict, Optional
from urllib.parse import urlencode

from app.core.config import settings

try:
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import Flow
    from google.auth.transport.requests import Request
except ImportError:
    Credentials = None
    Flow = None
    Request = None


class OAuth2Service:
    """Service for handling Google OAuth2 authentication flow."""

    # Google OAuth2 scopes for full Sheets and Drive access
    # These scopes allow the app to access ALL current and future Google Sheets
    # owned by or shared with the user, without requiring additional permissions
    SCOPES = [
        "https://www.googleapis.com/auth/spreadsheets",  # Full access to all spreadsheets
        "https://www.googleapis.com/auth/drive",  # Full access to Google Drive (not just readonly)
        "https://www.googleapis.com/auth/userinfo.email",  # For getting user email
        "https://www.googleapis.com/auth/userinfo.profile",  # For getting user profile
    ]

    def __init__(self):
        if Flow is None or Credentials is None:
            raise RuntimeError(
                "google-auth-oauthlib is required for OAuth2. "
                "Install with: pip install google-auth-oauthlib"
            )

        self.client_id = settings.google_oauth2_client_id
        self.client_secret = settings.google_oauth2_client_secret
        self.redirect_uri = settings.google_oauth2_redirect_uri

        if not self.client_id or not self.client_secret:
            raise RuntimeError(
                "GOOGLE_OAUTH2_CLIENT_ID and GOOGLE_OAUTH2_CLIENT_SECRET must be set"
            )

        if not self.redirect_uri:
            # Default redirect URI (should be set in production)
            self.redirect_uri = "http://localhost:8000/api/v1/oauth2/callback"

    def get_authorization_url(self, state: Optional[str] = None) -> str:
        """
        Generate Google OAuth2 authorization URL.

        Args:
            state: Optional state parameter for CSRF protection

        Returns:
            Authorization URL to redirect user to
        """
        flow = Flow.from_client_config(
            {
                "web": {
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                    "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                    "token_uri": "https://oauth2.googleapis.com/token",
                    "redirect_uris": [self.redirect_uri],
                }
            },
            scopes=self.SCOPES,
            redirect_uri=self.redirect_uri,
        )

        authorization_url, _ = flow.authorization_url(
            access_type="offline",  # Request refresh token
            include_granted_scopes="true",
            prompt="consent",  # Force consent screen to get refresh token
            state=state,
        )

        return authorization_url

    def exchange_code_for_tokens(
        self, authorization_code: str, state: Optional[str] = None
    ) -> Dict[str, any]:
        """
        Exchange authorization code for access and refresh tokens.

        Args:
            authorization_code: Authorization code from OAuth2 callback
            state: Optional state parameter for CSRF protection

        Returns:
            Dictionary with tokens and user info
        """
        print("\n" + "=" * 80)
        print("OAUTH2 SERVICE - EXCHANGING CODE FOR TOKENS")
        print("=" * 80)
        print(
            f"Authorization Code: {authorization_code[:50]}..."
            if len(authorization_code) > 50
            else f"Code: {authorization_code}"
        )
        print(f"State: {state}")
        print(f"Redirect URI: {self.redirect_uri}")
        print(f"Scopes: {self.SCOPES}")
        print("=" * 80 + "\n")

        try:
            # Use manual token exchange to avoid oauthlib's strict scope validation
            # Google may return scopes in different order or add 'openid' - this is normal
            print(
                "Exchanging authorization code for tokens (manual method to handle scope variations)..."
            )
            import requests
            from google.oauth2.credentials import Credentials
            from datetime import datetime, timedelta

            token_url = "https://oauth2.googleapis.com/token"
            token_data = {
                "code": authorization_code,
                "redirect_uri": self.redirect_uri,
                "grant_type": "authorization_code",
                "client_id": self.client_id,
                "client_secret": self.client_secret,
            }

            print("Making token request to Google...")
            response = requests.post(token_url, data=token_data)
            response.raise_for_status()
            token_response = response.json()

            print("✓ Token response received from Google")
            print(f"  - Has access token: {bool(token_response.get('access_token'))}")
            print(f"  - Has refresh token: {bool(token_response.get('refresh_token'))}")
            print(
                f"  - Expires in: {token_response.get('expires_in', 'unknown')} seconds"
            )
            granted_scopes_str = token_response.get("scope", "")
            print(f"  - Granted scopes: {granted_scopes_str[:150]}...")

            # Create credentials from the token response
            access_token = token_response.get("access_token")
            refresh_token = token_response.get("refresh_token")
            expires_in = token_response.get("expires_in", 3600)
            expiry = datetime.utcnow() + timedelta(seconds=expires_in)
            granted_scopes = granted_scopes_str.split() if granted_scopes_str else []

            if not access_token:
                raise Exception("No access token in response from Google")

            credentials = Credentials(
                token=access_token,
                refresh_token=refresh_token,
                token_uri=token_url,
                client_id=self.client_id,
                client_secret=self.client_secret,
                scopes=granted_scopes,
            )
            credentials.expiry = expiry

            print("✓ Credentials created from token response")
            print(f"  - Access token preview: {access_token[:30]}...")
            print(f"  - Has refresh token: {bool(refresh_token)}")
            print(f"  - Expiry: {expiry}")
            print(f"  - Scopes: {granted_scopes}")

            # Get user info using the credentials
            print("\nFetching user info from Google...")
            user_info = None

            # Method 1: Try using requests with the token directly
            try:
                import requests

                print("Attempting Method 1: Using token directly with requests...")
                if credentials.token:
                    headers = {"Authorization": f"Bearer {credentials.token}"}
                    response = requests.get(
                        "https://www.googleapis.com/oauth2/v2/userinfo", headers=headers
                    )
                    print(f"  Response status: {response.status_code}")
                    if response.status_code == 200:
                        user_info = response.json()
                        print(f"✓ User info retrieved via direct API call")
                    else:
                        print(f"  Response text: {response.text[:200]}")
                        raise Exception(
                            f"HTTP {response.status_code}: {response.text[:200]}"
                        )
                else:
                    raise ValueError("No access token available")
            except Exception as e1:
                print(f"Method 1 failed: {str(e1)}")

                # Method 2: Try using OAuth2 API with credentials
                try:
                    from googleapiclient.discovery import build

                    print(
                        "Attempting Method 2: Using OAuth2 API with credentials object..."
                    )
                    service = build("oauth2", "v2", credentials=credentials)
                    user_info = service.userinfo().get().execute()
                    print(f"✓ User info retrieved via OAuth2 API")
                except Exception as e2:
                    print(f"Method 2 failed: {str(e2)}")

                    # Method 3: Try refreshing credentials first
                    try:
                        print(
                            "Attempting Method 3: Refreshing credentials and retrying..."
                        )
                        if credentials.refresh_token:
                            from google.auth.transport.requests import Request

                            credentials.refresh(Request())
                            print(
                                "✓ Credentials refreshed, retrying direct API call..."
                            )
                            headers = {"Authorization": f"Bearer {credentials.token}"}
                            response = requests.get(
                                "https://www.googleapis.com/oauth2/v2/userinfo",
                                headers=headers,
                            )
                            response.raise_for_status()
                            user_info = response.json()
                            print(f"✓ User info retrieved after refresh")
                        else:
                            raise ValueError("No refresh token available")
                    except Exception as e3:
                        print(f"Method 3 failed: {str(e3)}")
                        raise Exception(
                            f"All methods failed to get user info. Last error: {str(e3)}"
                        )

            if user_info:
                print(f"✓ User info retrieved successfully")
                print(f"  - Email: {user_info.get('email')}")
                print(f"  - Name: {user_info.get('name')}")
                print(f"  - ID: {user_info.get('id')}")
            else:
                raise Exception("Failed to retrieve user info using all methods")

            result = {
                "access_token": credentials.token,
                "refresh_token": credentials.refresh_token,
                "token_uri": credentials.token_uri,
                "client_id": credentials.client_id,
                "client_secret": credentials.client_secret,
                "scopes": credentials.scopes,
                "expiry": (
                    credentials.expiry.isoformat() if credentials.expiry else None
                ),
                "user_email": user_info.get("email"),
                "user_name": user_info.get("name"),
                "user_id": user_info.get("id"),
            }

            print("\n" + "=" * 80)
            print("✅ TOKEN EXCHANGE COMPLETED SUCCESSFULLY")
            print("=" * 80 + "\n")

            return result

        except Exception as e:
            import traceback

            print("\n" + "=" * 80)
            print("❌ OAUTH2 SERVICE ERROR - TOKEN EXCHANGE FAILED")
            print("=" * 80)
            print(f"Error Type: {type(e).__name__}")
            print(f"Error Message: {str(e)}")
            print(f"\nFull Traceback:")
            print(traceback.format_exc())
            print("=" * 80 + "\n")
            raise

    def refresh_access_token(self, refresh_token: str) -> Dict[str, any]:
        """
        Refresh an expired access token using refresh token.

        Args:
            refresh_token: Refresh token from stored credentials

        Returns:
            Dictionary with new access token and expiry
        """
        credentials = Credentials(
            token=None,  # Will be refreshed
            refresh_token=refresh_token,
            token_uri="https://oauth2.googleapis.com/token",
            client_id=self.client_id,
            client_secret=self.client_secret,
            scopes=self.SCOPES,
        )

        # Refresh the token
        credentials.refresh(Request())

        return {
            "access_token": credentials.token,
            "expiry": credentials.expiry.isoformat() if credentials.expiry else None,
        }

    def get_credentials_from_dict(self, token_data: Dict[str, any]) -> Credentials:
        """
        Create Credentials object from stored token data.

        Args:
            token_data: Dictionary with token information

        Returns:
            Google Credentials object
        """
        credentials = Credentials(
            token=token_data.get("access_token"),
            refresh_token=token_data.get("refresh_token"),
            token_uri=token_data.get(
                "token_uri", "https://oauth2.googleapis.com/token"
            ),
            client_id=token_data.get("client_id", self.client_id),
            client_secret=token_data.get("client_secret", self.client_secret),
            scopes=token_data.get("scopes", self.SCOPES),
        )

        # Set expiry if available
        if token_data.get("expiry"):
            from datetime import datetime

            credentials.expiry = datetime.fromisoformat(token_data["expiry"])

        return credentials

    def revoke_token(self, token: str) -> bool:
        """
        Revoke an access or refresh token.

        Args:
            token: Access or refresh token to revoke

        Returns:
            True if successful
        """
        import requests

        response = requests.post(
            "https://oauth2.googleapis.com/revoke",
            params={"token": token},
            headers={"content-type": "application/x-www-form-urlencoded"},
        )

        return response.status_code == 200
