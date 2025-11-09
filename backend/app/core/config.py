"""Core configuration settings for the application."""

from pathlib import Path

from dotenv import load_dotenv
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


# Load .env file if it exists (before creating Settings instance)
# Try multiple locations: backend/.env, root/.env
env_paths = [
    Path(__file__).parent.parent / ".env",  # backend/.env
    Path(__file__).parent.parent.parent / ".env",  # root/.env
]

for env_path in env_paths:
    if env_path.exists():
        load_dotenv(env_path, override=False)
        break


class Settings(BaseSettings):
    """Application settings loaded from environment variables.

    Only these specific variables are loaded from .env file:
    - MONGODB_URL
    - MONGODB_DB
    - GOOGLE_CLOUD_PROJECT
    - VERTEX_AI_LOCATION
    """

    model_config = SettingsConfigDict(
        # env_file is not set here - we load .env manually above
        # BaseSettings will read from environment variables (including those loaded from .env)
        case_sensitive=False,
        extra="ignore",
    )

    # Database settings - loaded from .env file
    mongodb_url: str = Field(default="", validation_alias="MONGODB_URL")
    mongodb_db: str = Field(default="helpy-database", validation_alias="MONGODB_DB")

    # Google Cloud / Vertex AI settings - loaded from .env file
    google_cloud_project: str = Field(
        default="", validation_alias="GOOGLE_CLOUD_PROJECT"
    )
    vertex_ai_location: str = Field(
        default="us-central1", validation_alias="VERTEX_AI_LOCATION"
    )

    # Application settings - NOT loaded from .env (no validation_alias)
    # These will use defaults and won't be loaded from environment variables
    app_env: str = "development"
    webhook_secret: str = "dev-secret"

    # Email/SMS providers - NOT loaded from .env (no validation_alias)
    email_provider: str = "sendgrid"
    sms_provider: str = "sns"

    # SendGrid - NOT loaded from .env (no validation_alias)
    sendgrid_api_key: str = ""
    sender_email: str = "bot@assistant.com"

    # AWS (for SNS/SES) - NOT loaded from .env (no validation_alias)
    aws_region: str = "us-east-1"
    aws_access_key_id: str = ""
    aws_secret_access_key: str = ""

    @property
    def database_name(self) -> str:
        """Alias for mongodb_db for backward compatibility."""
        return self.mongodb_db


settings = Settings()
