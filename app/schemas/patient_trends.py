from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class BPTrendPoint(BaseModel):
    """Discrete blood pressure trend point."""

    effective_datetime: datetime = Field(description="Reading timestamp")
    systolic: float | None = Field(default=None, description="Systolic value")
    diastolic: float | None = Field(default=None, description="Diastolic value")
    unit: str = Field(default="mmHg", description="Unit of measurement")


class WeightTrendPoint(BaseModel):
    """Discrete body weight trend point."""

    effective_datetime: datetime = Field(description="Reading timestamp")
    value: float = Field(description="Numeric body weight measurement")
    unit: str = Field(default="kg", description="Unit of measurement")


class PatientTrendsResponse(BaseModel):
    """Chronological clinical trend data ready for charting visualizations."""

    patient_id: int = Field(description="Internal patient identifier")
    trend_type: Literal["bp", "weight"] = Field(description="Type of trend metric requested")
    readings_count: int = Field(description="Number of chronological readings returned")
    data: list[BPTrendPoint | WeightTrendPoint] = Field(
        default_factory=list,
        description="Chronologically sorted data points",
    )
