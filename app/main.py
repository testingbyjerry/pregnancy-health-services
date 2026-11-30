import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.router import api_router
from app.core.config import Settings, get_settings
from app.core.logging import setup_logging
from app.integrations.fhir.client import close_fhir_client

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Application lifespan context manager for startup and shutdown routines."""
    settings = get_settings()
    setup_logging(settings)
    logger.info(
        "Starting %s (v%s) in [%s] environment",
        settings.app_name,
        settings.app_version,
        settings.environment,
    )
    yield
    logger.info("Shutting down %s", settings.app_name)
    await close_fhir_client()


def create_app(settings: Settings | None = None) -> FastAPI:
    """Application factory for configuring and instantiating the FastAPI application."""
    if settings is None:
        settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        description=(
            "Backend services for maternal and pregnancy health assistance, "
            "providing clinical FHIR integration, safety evaluation, and triage escalation."
        ),
        version=settings.app_version,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        openapi_tags=[
            {
                "name": "Health",
                "description": "System health verification and uptime diagnostic endpoints.",
            },
            {
                "name": "Patients",
                "description": "Patient clinical summaries, vital trends, and FHIR synchronization.",
            },
            {
                "name": "Chat",
                "description": "Safety-first patient conversational intake and real-time triage evaluation.",
            },
            {
                "name": "Escalations",
                "description": "Clinical human review queue for triage escalation cases.",
            },
        ],
        lifespan=lifespan,
    )

    # Register modular routers
    app.include_router(api_router)

    return app


app = create_app()
