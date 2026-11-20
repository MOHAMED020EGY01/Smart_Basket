from __future__ import annotations

import logging
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


# Project root path (independent of current working directory)
BASE_DIR = Path(__file__).resolve().parent.parent

# Set up standard logging format
LOG_FORMAT = "%(asctime)s [%(levelname)s] %(message)s"
logging.basicConfig(level=logging.INFO, format=LOG_FORMAT)


class Settings(BaseSettings):
    # Base directories
    BASE_DIR: Path = BASE_DIR
    MODEL_DIR: Path = BASE_DIR / "Ai" / "Model" if (BASE_DIR / "Ai" / "Model").exists() else BASE_DIR / "Model"
    MODEL_PATH: Path = (
        MODEL_DIR / "yoloe-26x-seg.pt"
        if (MODEL_DIR / "yoloe-26x-seg.pt").exists()
        else MODEL_DIR / "best.pt"
    )
    VIDEOS_DIR: Path = BASE_DIR / "videos"
    ANALYZED_DIR: Path = VIDEOS_DIR / "analyzed"
    IMAGES_DIR: Path = BASE_DIR / "image"
    ANALYSIS_DIR: Path = IMAGES_DIR / "analysis"
    ANALYZED_IMAGES_DIR: Path = ANALYSIS_DIR / "images"
    LABELS_DIR: Path = ANALYSIS_DIR / "labels"

    # ESP32-CAM Configuration
    ESP32_IP: str = "192.168.137.2"
    ESP32_PORT: int = 81
    ESP32_STREAM_PATH: str = "/stream"
    
    @property
    def ESP32_STREAM_URL(self) -> str:
        return f"http://{self.ESP32_IP}:{self.ESP32_PORT}{self.ESP32_STREAM_PATH}"

    # Video Recording Configuration
    RECORDING_DURATION_SEC: int = 2
    FFMPEG_TIMEOUT_SEC: int = 10

    # Detection & Decision Rules
    AI_CONFIDENCE: float = 0.50
    MIN_DETECTED_FRAMES: int = 3
    TARGET_CLASSES: set[str] = {
        "bubble tea",
        "cup",
        "glass bottle",
        "glass jar",
        "glass container",
        "drinking glass",
    }
    CLASS_OUTPUT_MAPPING: dict[str, str] = {
        "bubble tea": "can",
        "cup": "glass",
        "glass bottle": "glass",
        "glass jar": "glass",
        "glass container": "glass",
        "drinking glass": "glass",
    }

    # Server Configuration
    HOST: str = "0.0.0.0"
    PORT: int = 8000

    model_config = SettingsConfigDict(
        env_prefix="APP_",
        case_sensitive=False,
        extra="ignore"
    )

    def ensure_directories(self) -> None:
        """Ensure all required directories exist."""
        self.VIDEOS_DIR.mkdir(parents=True, exist_ok=True)
        self.ANALYZED_DIR.mkdir(parents=True, exist_ok=True)
        self.IMAGES_DIR.mkdir(parents=True, exist_ok=True)
        self.ANALYSIS_DIR.mkdir(parents=True, exist_ok=True)
        self.ANALYZED_IMAGES_DIR.mkdir(parents=True, exist_ok=True)
        self.LABELS_DIR.mkdir(parents=True, exist_ok=True)


settings = Settings()
settings.ensure_directories()
