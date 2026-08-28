"""Camera service managing stream capture from ESP32-CAM via FFmpeg."""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime
from pathlib import Path
from app.config import settings

logger = logging.getLogger("CAMERA")


class CameraService:
    @staticmethod
    async def record_stream(duration: int | None = None) -> Path | None:
        """
        Records an MJPEG stream from the ESP32-CAM to an MP4 video file using FFmpeg.
        
        Returns Path to the saved video, or None if recording failed.
        """
        duration = duration or settings.RECORDING_DURATION_SEC
        timestamp = datetime.now().strftime("capture_%Y%m%d_%H%M%S")
        filename = f"{timestamp}.mp4"
        output_path = settings.VIDEOS_DIR / filename

        settings.VIDEOS_DIR.mkdir(parents=True, exist_ok=True)

        command = [
            "ffmpeg",
            "-y",
            "-i",
            settings.ESP32_STREAM_URL,
            "-t",
            str(duration),
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-preset",
            "ultrafast",
            str(output_path),
        ]

        logger.info(f"[CAMERA] Starting {duration}s recording from {settings.ESP32_STREAM_URL} -> {output_path.name}")

        try:
            process = await asyncio.create_subprocess_exec(
                *command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )

            try:
                stdout, stderr = await asyncio.wait_for(
                    process.communicate(),
                    timeout=settings.FFMPEG_TIMEOUT_SEC,
                )
            except asyncio.TimeoutError:
                logger.error(f"[CAMERA] FFmpeg timed out after {settings.FFMPEG_TIMEOUT_SEC}s. Terminating process.")
                try:
                    process.kill()
                except ProcessLookupError:
                    pass
                return None

            if process.returncode != 0:
                err_msg = stderr.decode(errors="replace").strip()
                logger.error(f"[CAMERA] FFmpeg failed with exit code {process.returncode}: {err_msg[:400]}")
                return None

            # Verify file exists and has data
            if not output_path.exists() or output_path.stat().st_size == 0:
                logger.error(f"[CAMERA] Output video file is missing or empty: {output_path}")
                return None

            logger.info(f"[CAMERA] Recording succeeded: {output_path} ({output_path.stat().st_size} bytes)")
            return output_path

        except FileNotFoundError:
            logger.error("[CAMERA] 'ffmpeg' executable was not found on PATH. Please ensure FFmpeg is installed.")
            return None
        except Exception as exc:
            logger.error(f"[CAMERA] Unexpected error during recording: {exc}", exc_info=True)
            return None


camera_service = CameraService()
