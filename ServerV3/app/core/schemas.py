"""Production schemas for Smart Cart hardware contract."""
from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field

HardwareClass = Literal["can", "glass", "bottle", "other"]


class ScanResponse(BaseModel):
    class_id: int = Field(..., description="0=can, 1=glass, 2=bottle, -1=other")
    class_name: HardwareClass = Field(..., serialization_alias="class")
    confidence: float = Field(..., ge=0.0, le=1.0)

    model_config = {
        "populate_by_name": True,
    }


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"


class ErrorResponse(BaseModel):
    error: str
