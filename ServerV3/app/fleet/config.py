"""Fleet settings and configuration."""
from __future__ import annotations

import os
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

SERVER_ROOT = Path(__file__).resolve().parent.parent.parent


class FleetSettings(BaseSettings):
    # Database path
    DB_PATH: Path = Path(os.getenv("FLEET_DB", str(SERVER_ROOT / "data" / "fleet.db")))

    # Security
    # Shared secret key for ESP32 devices to push syncs.
    DEVICE_KEY: str = os.getenv("DEVICE_KEY", "smartcart-fleet-device-key")

    # Optional admin password for Web Dashboard access.
    # If unset or empty, dashboard is public (no login required).
    DASH_PASSWORD: str = os.getenv("DASH_PASSWORD", "")

    # Session cookie name and signing secret
    SESSION_COOKIE_NAME: str = "smartcart_fleet_session"
    SECRET_KEY: str = os.getenv("FLEET_SECRET_KEY", "smartcart-fleet-secret-salt-2026")

    # Registration & Fleet Quotas
    AUTO_REGISTER: bool = os.getenv("AUTO_REGISTER", "1").lower() in ("1", "true", "yes")
    MAX_BASKETS: int = int(os.getenv("MAX_BASKETS", "50"))

    # Sync rate limits (requests per minute)
    RATE_LIMIT_SYNC: int = int(os.getenv("RATE_LIMIT_SYNC", "30"))

    # Command TTL in seconds (default 24h)
    COMMAND_TTL_S: int = int(os.getenv("COMMAND_TTL_S", str(24 * 3600)))

    # Events retention in days
    EVENTS_RETENTION_DAYS: int = int(os.getenv("FLEET_RETENTION_DAYS", "90"))

    # Offline threshold: offline if now - last_seen > 3 * SYNC_INTERVAL_S (Extended to 300s for hardware standby)
    SYNC_INTERVAL_S: int = int(os.getenv("SYNC_INTERVAL_S", "100"))
    OFFLINE_MULTIPLIER: float = 3.0

    STATIC_DIR: Path = Path(__file__).resolve().parent / "static"

    model_config = SettingsConfigDict(
        env_prefix="FLEET_",
        case_sensitive=False,
        extra="ignore",
    )


fleet_settings = FleetSettings()
