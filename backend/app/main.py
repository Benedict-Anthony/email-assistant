"""FastAPI application entry point."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import actions
from app.api.routes import admin
from app.api.routes import ai
from app.api.routes import chat
from app.api.routes import conversations
from app.api.routes import messages
from app.api.routes import oauth2


app = FastAPI(
    title="Email Assistant API", version="1.0", openapi_url="/api/v1/openapi.json"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(conversations.router, prefix="/api/v1", tags=["conversations"])
app.include_router(messages.router, prefix="/api/v1", tags=["messages"])
app.include_router(actions.router, prefix="/api/v1", tags=["actions"])
app.include_router(admin.router, prefix="/api/v1", tags=["admin"])
app.include_router(ai.router, prefix="/api/v1", tags=["ai"])
app.include_router(chat.router, prefix="/api/v1", tags=["chat"])
app.include_router(oauth2.router, prefix="/api/v1", tags=["oauth2"])


@app.get("/")
async def root() -> dict:
    """Root endpoint for health check."""
    return {"status": "ok", "service": "email-assistant", "version": "1.0"}
