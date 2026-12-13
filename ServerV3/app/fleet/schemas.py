"""Pydantic validation schemas for Fleet API."""
from __future__ import annotations

import re
from typing import Any, Literal
from pydantic import BaseModel, Field, field_validator

BASKET_ID_REGEX = re.compile(r"^SC-[0-9A-F]{6}$")
BOOT_ID_REGEX = re.compile(r"^[0-9A-Fa-f]{8}$")
PHYSICAL_DOORS = ("door1", "door2", "door3")


def _normalize_door_mapping(value: Any, *, reject_ambiguous: bool) -> dict[str, str | None]:
    """Normalizes new door->class mappings and legacy class->door mappings."""
    if not isinstance(value, dict):
        raise ValueError("door_mapping must be an object")

    if set(value).issubset(PHYSICAL_DOORS):
        normalized: dict[str, str | None] = {door: None for door in PHYSICAL_DOORS}
        for door, class_name in value.items():
            if class_name is None:
                continue
            if not isinstance(class_name, str):
                raise ValueError(f"Class assigned to {door} must be a string or null")
            normalized[door] = class_name.strip() or None
        return normalized

    normalized = {door: None for door in PHYSICAL_DOORS}
    ambiguous: set[str] = set()
    for class_name, raw_door in value.items():
        if not isinstance(class_name, str) or not isinstance(raw_door, str):
            raise ValueError("Legacy mappings must use string class names and door identifiers")
        door = str(raw_door).strip().lower()
        class_key = str(class_name).strip()
        if door not in PHYSICAL_DOORS or not class_key:
            raise ValueError("Legacy mappings must target door1, door2, or door3")
        if door in ambiguous:
            continue
        if normalized[door] is not None and normalized[door] != class_key:
            if reject_ambiguous:
                raise ValueError(
                    f"Legacy mapping assigns multiple classes to {door}; configure that door again"
                )
            normalized[door] = None
            ambiguous.add(door)
        else:
            normalized[door] = class_key
    return normalized


class CountsModel(BaseModel):
    door1: int = Field(ge=0, default=0)
    door2: int = Field(ge=0, default=0)
    door3: int = Field(ge=0, default=0)
    reject: int = Field(ge=0, default=0)
    error: int = Field(ge=0, default=0)

    model_config = {"extra": "allow"}


class CapacityModel(BaseModel):
    door1: int = Field(ge=1, default=5)
    door2: int = Field(ge=1, default=5)
    door3: int = Field(ge=1, default=5)

    model_config = {"extra": "allow"}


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
    counts: CountsModel | None = None
    capacity: CapacityModel | None = None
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


class BasketCreateRequest(BaseModel):
    basket_id: str = Field(description="Format: SC-<last 6 hex uppercase>")
    name: str = Field(default="", max_length=64)
    location: str = Field(default="", max_length=128)

    model_config = {"extra": "forbid"}

    @field_validator("basket_id")
    @classmethod
    def validate_basket_id(cls, v: str) -> str:
        v_upper = v.strip().upper()
        if not BASKET_ID_REGEX.match(v_upper):
            raise ValueError(f"Invalid basket_id format: '{v}'. Must match pattern ^SC-[0-9A-F]{{6}}$")
        return v_upper


class BasketPatchRequest(BaseModel):
    new_basket_id: str | None = Field(default=None, description="Format: SC-<last 6 hex uppercase>")
    name: str | None = Field(default=None, max_length=64)
    location: str | None = Field(default=None, max_length=128)

    model_config = {"extra": "forbid"}

    @field_validator("new_basket_id")
    @classmethod
    def validate_new_basket_id(cls, v: str | None) -> str | None:
        if v is None:
            return None
        v_upper = v.strip().upper()
        if not BASKET_ID_REGEX.match(v_upper):
            raise ValueError(f"Invalid basket_id format: '{v}'. Must match pattern ^SC-[0-9A-F]{{6}}$")
        return v_upper


class ResetCommandRequest(BaseModel):
    classes: list[str] | Literal["all"] = "all"

    model_config = {"extra": "forbid"}


class LoginRequest(BaseModel):
    password: str

    model_config = {"extra": "forbid"}


class BinConfigModel(BaseModel):
    basket_id: str
    allowed_classes: list[str] = Field(default_factory=list)
    door_mapping: dict[str, str | None] = Field(
        default_factory=lambda: {door: None for door in PHYSICAL_DOORS}
    )
    confidence_thresholds: dict[str, float] = Field(default_factory=dict)
    default_threshold: float = Field(ge=0.0, le=1.0, default=0.75)
    model_name: str = Field(default="best.pt", description="Assigned AI model filename from Ai/Model/")
    updated_at: int | None = None


class BinConfigUpdateRequest(BaseModel):
    door_mapping: dict[str, str | None] = Field(
        default_factory=lambda: {door: None for door in PHYSICAL_DOORS}
    )
    confidence_thresholds: dict[str, float] = Field(default_factory=dict)
    default_threshold: float = Field(ge=0.0, le=1.0, default=0.75)
    model_name: str = Field(default="best.pt", description="Target model filename")

    @field_validator("door_mapping", mode="before")
    @classmethod
    def validate_door_mapping(cls, value: Any) -> dict[str, str | None]:
        return _normalize_door_mapping(value, reject_ambiguous=True)

    @field_validator("confidence_thresholds")
    @classmethod
    def validate_thresholds(cls, v: dict[str, float]) -> dict[str, float]:
        for cls_name, th in v.items():
            if not (0.0 <= th <= 1.0):
                raise ValueError(
                    f"Threshold for '{cls_name}' must be between 0.0 and 1.0, got {th}"
                )
        return v
