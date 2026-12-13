"""Production schemas for Smart Cart hardware contract."""
from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field

HardwareClass = str


class ScanResponse(BaseModel):
    class_id: int = Field(..., description="Detected class index (or -1 if other/unrecognized)")
    class_name: str = Field(..., serialization_alias="class", description="Detected class label from active model")
    confidence: float = Field(..., ge=0.0, le=1.0)
    action: Literal["open", "reject"] = Field(default="open", description="Server decision: open or reject")
    door: str | None = Field(default=None, description="Target door identifier to open: door1, door2, door3, or null")

    model_config = {
        "populate_by_name": True,
    }


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"


class ErrorResponse(BaseModel):
    error: str
