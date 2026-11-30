"""Pydantic schemas for intermediate FHIR resource parsing and validation."""

from pydantic import BaseModel, Field


class FHIRCoding(BaseModel):
    system: str | None = None
    code: str | None = None
    display: str | None = None


class FHIRCodeableConcept(BaseModel):
    coding: list[FHIRCoding] = Field(default_factory=list)
    text: str | None = None


class FHIRQuantity(BaseModel):
    value: float | None = None
    unit: str | None = None
    system: str | None = None
    code: str | None = None
