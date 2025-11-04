from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.api.routes.conversations import router as conversations_router
from app.api.routes.messages import router as messages_router
from app.api.routes.actions import router as actions_router
from app.api.routes.admin import router as admin_router
from app.api.routes.ai import router as ai_router
from app.api.routes.chat import router as chat_router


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


app.include_router(conversations_router, prefix="/api/v1", tags=["conversations"])
app.include_router(messages_router, prefix="/api/v1", tags=["messages"])
app.include_router(actions_router, prefix="/api/v1", tags=["actions"])
app.include_router(admin_router, prefix="/api/v1", tags=["admin"])
app.include_router(ai_router, prefix="/api/v1", tags=["ai"])
app.include_router(chat_router, prefix="/api/v1", tags=["chat"])


@app.get("/")
def root():
    return {"status": "ok", "service": "email-assistant", "version": "1.0"}
