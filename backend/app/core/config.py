"""Core configuration settings for the application."""

import os
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    mongodb_url: str = os.getenv("MONGODB_URL", "")
    database_name: str = os.getenv("MONGODB_DB", "helpy-database")
    app_env: str = os.getenv("APP_ENV", "development")
    # Optional shared secret for webhook HMAC
    webhook_secret: str = os.getenv("WEBHOOK_SECRET", "dev-secret")
    # Providers
    email_provider: str = os.getenv("EMAIL_PROVIDER", "sendgrid")  # sendgrid|ses|mock
    sms_provider: str = os.getenv("SMS_PROVIDER", "sns")  # sns|mock
    # SendGrid
    sendgrid_api_key: str = os.getenv("SENDGRID_API_KEY", "")
    # AWS (for SNS/SES)
    aws_region: str = os.getenv("AWS_REGION", "us-east-1")
    aws_access_key_id: str = os.getenv("AWS_ACCESS_KEY_ID", "")
    aws_secret_access_key: str = os.getenv("AWS_SECRET_ACCESS_KEY", "")


settings = Settings()
