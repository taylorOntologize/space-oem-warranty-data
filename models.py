"""Pydantic models for warranty data schemas and LLM structured outputs."""

from datetime import date
from typing import List, Optional

from pydantic import BaseModel, Field


# LLM Structured Output Models
class ComplaintBatch(BaseModel):
    """Structured output for warranty complaints."""

    complaints: List[str] = Field(description="List of customer complaint texts")


class TechnicianNotesBatch(BaseModel):
    """Structured output for technician diagnostic notes."""

    notes: List[str] = Field(description="List of technician diagnostic notes")


class DescriptionBatch(BaseModel):
    """Structured output for part or model descriptions."""

    descriptions: List[str] = Field(description="List of technical descriptions")


class QualityNotesBatch(BaseModel):
    """Structured output for production quality notes."""

    notes: List[str] = Field(description="List of quality control notes")


class ResolutionSummaryBatch(BaseModel):
    """Structured output for resolution summaries."""

    summaries: List[str] = Field(description="List of resolution summary texts")


# Data Table Models
class OEMCustomer(BaseModel):
    """OEM customer data model."""

    oem_id: int
    oem_name: str
    region: str
    oem_description: str


class SpacecraftModel(BaseModel):
    """Spacecraft model data model."""

    model_id: int
    oem_id: int
    model_name: str
    ship_role: str
    start_service_year: int
    end_service_year: Optional[int]
    model_description: str


class Part(BaseModel):
    """Part data model."""

    part_id: int
    part_number: str
    part_category: str
    part_description: str


class ProductionBatch(BaseModel):
    """Production batch data model."""

    batch_id: int
    part_id: int
    production_facility: str
    production_date: date
    shift_code: str
    quantity_produced: int
    quality_notes: str


class WarrantyClaim(BaseModel):
    """Warranty claim data model."""

    claim_id: str
    oem_id: int
    model_id: int
    part_id: int
    batch_id: Optional[int]
    hull_id: str
    spacecraft_service_year: int
    commission_date: date
    failure_date: date
    failure_mode: str
    customer_complaint: str
    technician_notes: str
    claim_status: str
    flight_hours_at_failure: int
    labor_cost_credits: float
    material_cost_credits: float
    under_warranty: bool
    service_station_code: str
    resolution_summary: str
