"""Pydantic validation schemas for Fleet API."""
from __future__ import annotations

import re
from typing import Any, Literal
from pydantic import BaseModel, Field, field_validator

BASKET_ID_REGEX = re.compile(r"^SC-[0-9A-F]{6}$")
BOOT_ID_REGEX = re.compile(r"^[0-9A-Fa-f]{8}$")


class CountsModel(BaseModel):
    can: int = Field(ge=0, default=0)
    glass: int = Field(ge=0, default=0)
    bottle: int = Field(ge=0, default=0)
    reject: int = Field(ge=0, default=0)
    error: int = Field(ge=0, default=0)

    model_config = {"extra": "forbid"}


class CapacityModel(BaseModel):
    can: int = Field(ge=1, default=5)
    glass: int = Field(ge=1, default=5)
    bottle: int = Field(ge=1, default=5)

    model_config = {"extra": "forbid"}


class LastItemModel(BaseModel):
    class_: str | None = Field(default=None, alias="class")
    age_s: int | None = Field(ge=0, default=None)

    model_config = {"populate_by_name": True, "extra": "forbid"}


class SyncRequest(BaseModel):
    basket_id: str = Field(description="Format: SC-<last 6 hex uppercase>")
    boot_id: str = Field(default="00000001", description="Random 32-bit hex (8 characters)")
    seq: int = Field(ge=1, description="Monotonically increasing sequence per boot_id")
    fw_version: str = Field(max_length=32, default="3.0.0")
    uptime_s: int = Field(ge=0)
    total_runtime_s: int = Field(ge=0, default=0)
    boot_count: int = Field(ge=1, default=1)
    rssi: int = Field(ge=-120, le=0, default=-60)
    ip: str = Field(max_length=45, default="0.0.0.0")
    counts: CountsModel = Field(default_factory=CountsModel)
    capacity: CapacityModel = Field(default_factory=CapacityModel)
    last_item: LastItemModel | None = None
    acked_commands: list[int] = Field(default_factory=list)

    model_config = {"extra": "forbid"}

    @field_validator("basket_id")
    @classmethod
    def validate_basket_id(cls, v: str) -> str:
        v_upper = v.strip().upper()
        if not BASKET_ID_REGEX.match(v_upper):
            raise ValueError(f"Invalid basket_id format: '{v}'. Must match pattern ^SC-[0-9A-F]{{6}}$")
        return v_upper

    @field_validator("boot_id")
    @classmethod
    def validate_boot_id(cls, v: str) -> str:
        v_clean = v.strip().upper()
        if not v_clean:
            return "00000001"
        return v_clean[:8].zfill(8)


class CommandItem(BaseModel):
    id: int
    type: str
    payload: Any


class SyncResponse(BaseModel):
    server_time: int
    interval_s: int
    commands: list[CommandItem] = Field(default_factory=list)
    ignored_acks: list[int] = Field(default_factory=list)


class BasketPatchRequest(BaseModel):
    name: str | None = Field(default=None, max_length=64)
    location: str | None = Field(default=None, max_length=128)

    model_config = {"extra": "forbid"}


class ResetCommandRequest(BaseModel):
    classes: list[Literal["can", "glass", "bottle", "all"]] | Literal["all"] = "all"

    model_config = {"extra": "forbid"}


class LoginRequest(BaseModel):
    password: str

    model_config = {"extra": "forbid"}
