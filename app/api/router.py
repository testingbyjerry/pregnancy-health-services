from fastapi import APIRouter

from app.api.routes import chat, escalations, health, patients

api_router = APIRouter()

# Core diagnostic and health endpoints
api_router.include_router(health.router)

# Versioned clinical API endpoints
api_router.include_router(patients.router, prefix="/api/v1")
api_router.include_router(chat.router, prefix="/api/v1")
api_router.include_router(escalations.router, prefix="/api/v1")
