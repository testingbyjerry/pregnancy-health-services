from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Schema for service health status response."""

    status: Literal["healthy", "degraded", "unhealthy"] = Field(
        default="healthy",
        description="Overall service operational health status.",
        examples=["healthy"],
    )
    app_name: str = Field(
        description="Name of the backend service.",
        examples=["Pregnancy Health Services API"],
    )
    version: str = Field(
        description="Application version string.",
        examples=["0.1.0"],
    )
    environment: str = Field(
        description="Current runtime environment.",
        examples=["development"],
    )
    timestamp: datetime = Field(
        description="UTC timestamp of the health check inspection.",
    )
