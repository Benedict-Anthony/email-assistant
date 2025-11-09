"""Database connection and utilities."""

from typing import Optional

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase

from app.core.config import settings


mongo_client: Optional[AsyncIOMotorClient] = None


async def get_database() -> AsyncIOMotorDatabase:
    """Get MongoDB database instance."""
    global mongo_client
    if mongo_client is None:
        if not settings.mongodb_url:
            raise RuntimeError(
                "MONGODB_URL is not configured. "
                "Please set it in your environment variables or .env file."
            )
        mongo_client = AsyncIOMotorClient(settings.mongodb_url)
    return mongo_client[settings.database_name]
