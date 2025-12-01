"""Core configuration settings for the application.

All environment variables are loaded from .env file via Docker entrypoint script.
The docker-entrypoint.sh script loads /app/.env file at container startup,
which sets all environment variables in os.environ before the app starts.

Priority order:
1. os.environ (populated by docker-entrypoint.sh from .env file or Cloud Run env vars)
2. Field defaults (if not set)

For Cloud Run: .env file is copied into the Docker image and loaded at startup.
Cloud Run can also set environment variables via --set-env-vars which take precedence.
"""

import os
from pathlib import Path

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def _load_env_file_for_missing_vars():
    """Load .env file only for environment variables that don't exist in os.environ.

    This ensures Cloud Run environment variables always take priority over .env file.
    """
    from dotenv import dotenv_values

    env_paths = [
        Path(__file__).parent.parent / ".env",  # backend/.env
        Path(__file__).parent.parent.parent / ".env",  # root/.env
    ]

    for env_path in env_paths:
        if env_path.exists():
            # Load .env file values
            env_values = dotenv_values(env_path)
            # Only set environment variables that don't already exist in os.environ
            for key, value in env_values.items():
                if key and value and key not in os.environ:
                    os.environ[key] = value
            break


# Load .env file for missing environment variables (local dev fallback)
# This runs BEFORE Settings class is instantiated
_load_env_file_for_missing_vars()


class Settings(BaseSettings):
    """Application settings loaded from environment variables.

    Environment variables are loaded by docker-entrypoint.sh from /app/.env file
    at container startup, which populates os.environ before this class is instantiated.

    Priority order:
    1. os.environ (loaded from .env file by Docker entrypoint or Cloud Run env vars)
    2. Field defaults (fallback if not set)
    """

    model_config = SettingsConfigDict(
        # BaseSettings reads from os.environ automatically
        # Disable automatic .env file loading since we handle it manually
        env_file=None,
        env_file_encoding="utf-8",
        case_sensitive=False,  # Case-insensitive environment variable matching
        extra="ignore",  # Ignore extra fields
        env_ignore_empty=False,  # Don't ignore empty values
        # BaseSettings automatically converts field names:
        # google_oauth2_client_id -> GOOGLE_OAUTH2_CLIENT_ID
    )

    # Database settings
    mongodb_url: str = Field(default="")
    mongodb_db: str = Field(default="helpy-database")

    # Google Cloud / Vertex AI settings
    google_cloud_project: str = Field(default="")
    vertex_ai_location: str = Field(default="us-central1")

    # Google OAuth2 settings - loaded from .env file via Docker entrypoint
    google_oauth2_client_id: str = Field(default="")
    google_oauth2_client_secret: str = Field(default="")
    google_oauth2_redirect_uri: str = Field(default="")

    # Frontend URL for OAuth2 redirects - loaded from .env file
    frontend_url: str = Field(default="")

    @model_validator(mode="before")
    @classmethod
    def ensure_os_environ_priority(cls, data: dict) -> dict:
        """Explicitly read from os.environ to ensure Cloud Run variables take priority.

        This validator runs BEFORE field validation, ensuring we always check
        os.environ first (which contains Cloud Run environment variables).

        Args:
            data: Input data dictionary (may be None or dict)

        Returns:
            Updated data dictionary with values from os.environ
        """
        if data is None:
            data = {}

        # Explicitly read from os.environ first (Cloud Run sets these)
        # Map environment variable names to field names
        env_var_to_field = {
            "MONGODB_URL": "mongodb_url",
            "MONGODB_DB": "mongodb_db",
            "GOOGLE_CLOUD_PROJECT": "google_cloud_project",
            "VERTEX_AI_LOCATION": "vertex_ai_location",
            "GOOGLE_OAUTH2_CLIENT_ID": "google_oauth2_client_id",
            "GOOGLE_OAUTH2_CLIENT_SECRET": "google_oauth2_client_secret",
            "GOOGLE_OAUTH2_REDIRECT_URI": "google_oauth2_redirect_uri",
            "FRONTEND_URL": "frontend_url",
        }

        # Read directly from os.environ (highest priority)
        for env_var_name, field_name in env_var_to_field.items():
            env_value = os.getenv(env_var_name)
            if env_value:
                # os.environ takes precedence - set it in data
                data[field_name] = env_value

        return data

    @model_validator(mode="after")
    def final_env_check(self):
        """Final validation to ensure OAuth2 settings are loaded from os.environ.

        This runs AFTER all field validation as a final safety check.
        Ensures Cloud Run environment variables are NEVER missed.
        """
        # Ultimate fallback: read directly from os.environ
        # This guarantees Cloud Run env vars are always picked up
        if not self.google_oauth2_client_id:
            self.google_oauth2_client_id = os.getenv("GOOGLE_OAUTH2_CLIENT_ID", "")
        if not self.google_oauth2_client_secret:
            self.google_oauth2_client_secret = os.getenv(
                "GOOGLE_OAUTH2_CLIENT_SECRET", ""
            )
        if not self.google_oauth2_redirect_uri:
            self.google_oauth2_redirect_uri = os.getenv(
                "GOOGLE_OAUTH2_REDIRECT_URI", ""
            )
        if not self.frontend_url:
            self.frontend_url = os.getenv("FRONTEND_URL", "")

        # Ensure other critical settings are also loaded
        if not self.mongodb_url:
            self.mongodb_url = os.getenv("MONGODB_URL", "")
        if not self.google_cloud_project:
            self.google_cloud_project = os.getenv("GOOGLE_CLOUD_PROJECT", "")

        return self

    # Application settings - NOT loaded from environment
    app_env: str = "development"
    webhook_secret: str = "dev-secret"

    # Email/SMS providers - NOT loaded from environment
    email_provider: str = "sendgrid"
    sms_provider: str = "sns"

    # SendGrid - NOT loaded from environment
    sendgrid_api_key: str = ""
    sender_email: str = "bot@assistant.com"

    # AWS (for SNS/SES) - NOT loaded from environment
    aws_region: str = "us-east-1"
    aws_access_key_id: str = ""
    aws_secret_access_key: str = ""

    @property
    def database_name(self) -> str:
        """Alias for mongodb_db for backward compatibility."""
        return self.mongodb_db


# Create settings instance
# This will read from os.environ first (Cloud Run), then .env file (local dev)
settings = Settings()
