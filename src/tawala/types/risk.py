"""Risk type definitions for the Tawala SDK.

Defines Pydantic models for risk data.
"""
from uuid import UUID

from pydantic import BaseModel


class RiskCreate(BaseModel):
    """Fields accepted when creating a risk."""

    title: str
    category_id: UUID | None = None
    description: str | None = None


class RiskUpdate(BaseModel):
    """Fields accepted when updating a risk."""

    title: str | None = None
    category_id: UUID | None = None
    description: str | None = None


class Risk(RiskCreate):
    """Schema for a risk.
    
    Attributes:
        id: Unique identifier for the risk.
        title: Title or name of the risk.
        description: Detailed description of the risk.
    """
    id: str