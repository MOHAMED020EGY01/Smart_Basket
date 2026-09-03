"""ServerV2 application bootstrap and lifespan management."""
from __future__ import annotations

import asyncio
import logging
import multiprocessing as mp
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.api.routes import router, set_worker_queues
from app.models.schemas import DetectionResult
from app.services.job_manager import job_manager
from app.workers.detection_worker import detection_worker_main
from app.workers.annotation_worker import annotation_worker_main

logger = logging.getLogger("SYSTEM")

# Windows-safe Multiprocessing context
MP_CONTEXT = mp.get_context("spawn")

# Inter-process queues
DETECTION_QUEUE: mp.Queue = MP_CONTEXT.Queue()
ANNOTATION_QUEUE: mp.Queue = MP_CONTEXT.Queue()
RESULT_QUEUE: mp.Queue = MP_CONTEXT.Queue()

# Worker processes
DETECTION_WORKER: mp.Process | None = None
ANNOTATION_WORKER: mp.Process | None = None
RESULT_LISTENER_TASK: asyncio.Task | None = None


async def result_queue_listener() -> None:
    """Listens asynchronously to result_queue and dispatches results to job_manager."""
    logger.info("[WORKER] Result queue listener started")
    while True:
        try:
            result = await asyncio.to_thread(RESULT_QUEUE.get)
            if result is None:
                break

            result_type = result.get("type")
            job_id = result.get("job_id", "unknown")

            if result_type == "detection_completed":
                detection_model = DetectionResult(
                    detected=result["detected"],
                    target_class=result["class"],
                    classes=result.get("classes", []),
                    frames=result.get("frames", 0),
                    total_frames=result.get("total_frames", 0),
                    confidence=result.get("confidence", 0.0),
                )
                job_manager.resolve_detection(job_id, detection_model)

            elif result_type == "detection_failed":
                job_manager.fail_detection(job_id, result.get("error", "Detection worker failed"))

            elif result_type == "annotation_completed":
                raw_annotated_path = result.get("annotated_video")
                rel_annotated_url = None
                if raw_annotated_path:
                    raw_p = Path(raw_annotated_path)
                    filename = raw_p.name
                    if raw_p.suffix.lower() in [".jpg", ".jpeg", ".png"]:
                        rel_annotated_url = f"/image/analysis/images/{filename}"
                    else:
                        rel_annotated_url = f"/videos/analyzed/{filename}"

                job_manager.update_annotation(
                    job_id,
                    success=True,
                    annotated_video=rel_annotated_url,
                )

            elif result_type == "annotation_failed":
                job_manager.update_annotation(
                    job_id,
                    success=False,
                    error=result.get("error", "Annotation worker failed"),
                )

        except asyncio.CancelledError:
            break
        except Exception as exc:
            logger.error(f"[WORKER] Unexpected error in result listener: {exc}", exc_info=True)


def start_workers() -> None:
    """Spawns Detection and Annotation workers in isolated OS processes."""
    global DETECTION_WORKER, ANNOTATION_WORKER

    if not settings.MODEL_PATH.exists():
        raise FileNotFoundError(f"YOLO model weight file not found at: {settings.MODEL_PATH}")

    # Start Detection Worker
    DETECTION_WORKER = MP_CONTEXT.Process(
        target=detection_worker_main,
        args=(
            DETECTION_QUEUE,
            RESULT_QUEUE,
            str(settings.MODEL_PATH),
            settings.AI_CONFIDENCE,
            settings.MIN_DETECTED_FRAMES,
            settings.TARGET_CLASSES,
            settings.CLASS_OUTPUT_MAPPING,
        ),
        daemon=True,
    )
    DETECTION_WORKER.start()
    logger.info("[SYSTEM] Detection Worker process started successfully")

    # Start Annotation Worker
    ANNOTATION_WORKER = MP_CONTEXT.Process(
        target=annotation_worker_main,
        args=(
            ANNOTATION_QUEUE,
            RESULT_QUEUE,
            str(settings.MODEL_PATH),
            settings.AI_CONFIDENCE,
            settings.TARGET_CLASSES,
        ),
        daemon=True,
    )
    ANNOTATION_WORKER.start()
    logger.info("[SYSTEM] Annotation Worker process started successfully")


def stop_workers() -> None:
    """Gracefully shuts down multiprocessing workers."""
    global DETECTION_WORKER, ANNOTATION_WORKER

    logger.info("[SYSTEM] Shutting down AI workers...")

    # Post termination sentinels
    try:
        DETECTION_QUEUE.put(None)
    except Exception:
        pass

    try:
        ANNOTATION_QUEUE.put(None)
    except Exception:
        pass

    if DETECTION_WORKER and DETECTION_WORKER.is_alive():
        DETECTION_WORKER.join(timeout=3)
        if DETECTION_WORKER.is_alive():
            DETECTION_WORKER.terminate()

    if ANNOTATION_WORKER and ANNOTATION_WORKER.is_alive():
        ANNOTATION_WORKER.join(timeout=3)
        if ANNOTATION_WORKER.is_alive():
            ANNOTATION_WORKER.terminate()

    DETECTION_WORKER = None
    ANNOTATION_WORKER = None
    logger.info("[SYSTEM] AI workers stopped.")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan context managing startup and shutdown."""
    global RESULT_LISTENER_TASK

    # 1. Start long-lived worker processes
    start_workers()

    # 2. Inject queues into API router
    set_worker_queues(DETECTION_QUEUE, ANNOTATION_QUEUE)

    # 3. Start background result queue consumer
    RESULT_LISTENER_TASK = asyncio.create_task(result_queue_listener())

    logger.info("[SYSTEM] Server initialization complete. Ready for requests.")
    try:
        yield
    finally:
        logger.info("[SYSTEM] Initiating server shutdown sequence...")
        if RESULT_LISTENER_TASK:
            RESULT_LISTENER_TASK.cancel()
            try:
                await RESULT_LISTENER_TASK
            except asyncio.CancelledError:
                pass
        stop_workers()


def create_app() -> FastAPI:
    """Factory function for FastAPI application."""
    app = FastAPI(
        title="ServerV2 AI Vision & ESP32-CAM Decision Service",
        description="High-performance, decoupled computer vision and decision server for ESP32-CAM sorting hardware.",
        version="2.0.0",
        lifespan=lifespan,
    )

    # Mount static files for video and image previews
    app.mount("/videos", StaticFiles(directory=str(settings.VIDEOS_DIR)), name="videos")
    app.mount("/image", StaticFiles(directory=str(settings.IMAGES_DIR)), name="image")

    # Register API routes
    app.include_router(router)

    return app


app = create_app()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host=settings.HOST, port=settings.PORT)