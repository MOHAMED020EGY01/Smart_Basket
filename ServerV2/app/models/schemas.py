"""Pydantic schemas and data models for ServerV2."""
from __future__ import annotations

from enum import Enum
from typing import Any
from pydantic import BaseModel, Field


class JobStatus(str, Enum):
    QUEUED = "queued"
    RECORDING = "recording"
    PROCESSING = "processing"
    ACCEPTED = "ACCEPTED"
    REJECTED = "REJECT"
    COMPLETED = "completed"
    FAILED = "failed"


class TaskStatus(str, Enum):
    QUEUED = "queued"
    RECORDING = "recording"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class DecisionStatus(str, Enum):
    ACCEPTED = "ACCEPTED"
    REJECT = "REJECT"


class DecisionDirection(str, Enum):
    RIGHT = "right"
    LEFT = "left"
    NONE = "none"


class DecisionResult(BaseModel):
    status: DecisionStatus
    target_class: str = Field(..., alias="class")
    direction: DecisionDirection

    model_config = {
        "populate_by_name": True
    }


class DetectionResult(BaseModel):
    detected: bool
    target_class: str = Field(..., alias="class")
    classes: list[str] = Field(default_factory=list)
    frames: int = 0
    total_frames: int = 0
    confidence: float = 0.0

    model_config = {
        "populate_by_name": True
    }


class ScanResponse(BaseModel):
    success: bool
    job_id: str
    status: DecisionStatus
    target_class: str = Field(..., alias="class")
    direction: DecisionDirection
    video: str | None = None
    detail: str | None = None

    model_config = {
        "populate_by_name": True
    }


class JobDetailResponse(BaseModel):
    job_id: str
    overall_status: str
    recording_status: TaskStatus
    detection_status: TaskStatus
    decision_status: TaskStatus
    annotation_status: TaskStatus
    decision: DecisionResult | None = None
    detection: DetectionResult | None = None
    video: str | None = None
    annotated_video: str | None = None
    error: str | None = None
    created_at: str
    completed_at: str | None = None
