"""Configuration specific to the Smart Cart Hardware Test System."""
from __future__ import annotations

import os
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent.parent


class TestSettings(BaseSettings):
    # Test authentication token
    TOKEN: str = os.getenv("TEST_TOKEN", "smartcart-test-token-change-me")

    # Target device hosts (mDNS or IP)
    WROOM_HOST: str = os.getenv("TEST_WROOM_HOST", "smartcart-wroom.local")
    CAM_HOST: str = os.getenv("TEST_CAM_HOST", "smartcart-cam.local")

    # Offline simulator flag (Default to 1 in new air-gapped architecture unless explicitly disabled)
    SIM: bool = os.getenv("TEST_SIM", "1").lower() in ("1", "true", "yes")

    # AI decision threshold for camera test
    AI_CONFIDENCE_THRESHOLD: float = 0.70

    # Persistence file path for reports
    RESULTS_FILE: Path = BASE_DIR / "app" / "test_system" / "test_results.json"

    # Static assets directory
    STATIC_DIR: Path = Path(__file__).resolve().parent / "static"

    model_config = SettingsConfigDict(
        env_prefix="APP_TEST_",
        case_sensitive=False,
        extra="ignore",
    )


test_settings = TestSettings()
