"""Production core configuration for Smart Cart AI Server."""
from __future__ import annotations

import os
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent.parent


class CoreSettings(BaseSettings):
    # Network server settings
    HOST: str = "0.0.0.0"
    PORT: int = 8000

    # Model paths
    BASE_DIR: Path = BASE_DIR
    MODEL_DIR: Path = (
        BASE_DIR / "Ai" / "Model" if (BASE_DIR / "Ai" / "Model").exists() else BASE_DIR / "Model"
    )
    MODEL_PATH: Path = (
        MODEL_DIR / "best.pt"
        if (MODEL_DIR / "best.pt").exists()
        else MODEL_DIR / "yoloe-26x-seg.pt"
    )

    # Mock mode flag: MOCK=1 skips model and returns cycling mock predictions
    MOCK: bool = os.getenv("MOCK", "0").lower() in ("1", "true", "yes")

    # Internal prediction sensitivity
    INTERNAL_CONF: float = 0.7

    # Hardware target classes expected by Smart Cart
    TARGET_CLASSES: set[str] = {"can", "glass", "bottle"}

    # Class mapping dict: Maps model output class labels to hardware classes
    CLASS_MAPPING: dict[str, str] = {
        "can": "can",
        "glass": "glass",
        "bottle": "bottle",
    }

    model_config = SettingsConfigDict(
        env_prefix="APP_",
        case_sensitive=False,
        extra="ignore",
    )


core_settings = CoreSettings()
