"""FastAPI routes for scan trigger and job status queries."""
from __future__ import annotations

import logging
import uuid
from pathlib import Path
from datetime import datetime
from fastapi import APIRouter, HTTPException, Request, status
from fastapi.responses import FileResponse, JSONResponse

from app.config import settings
from app.models.schemas import (
    DecisionResult,
    DecisionStatus,
    DecisionDirection,
    JobDetailResponse,
    ScanResponse,
)
from app.services.camera_service import camera_service
from app.services.decision_service import decision_service
from app.services.job_manager import job_manager

logger = logging.getLogger("API")
router = APIRouter()

# Global worker queues populated at application lifespan startup
DETECTION_QUEUE = None
ANNOTATION_QUEUE = None


def set_worker_queues(det_q, ann_q):
    """Sets the multiprocessing queue handles."""
    global DETECTION_QUEUE, ANNOTATION_QUEUE
    DETECTION_QUEUE = det_q
    ANNOTATION_QUEUE = ann_q


@router.get("/", response_class=FileResponse)
async def home():
    """Serves the dashboard index.html."""
    index_file = settings.BASE_DIR / "index.html"
    if not index_file.exists():
        raise HTTPException(status_code=404, detail="index.html not found")
    return FileResponse(index_file)


@router.api_route("/scan", methods=["POST", "GET"], response_model=ScanResponse, status_code=status.HTTP_200_OK)
async def scan(request: Request):
    """
    Synchronous Fast-Path endpoint triggered by ESP32-CAM or UI.
    Supports both:
    1. Single JPEG frame upload (Content-Type: image/jpeg or raw JPEG binary in body).
    2. Stream trigger (empty POST/GET) -> Records stream via FFmpeg.
    
    Both inputs are passed through the exact same detection, annotation, decision, and job tracking pipeline.
    """
    if DETECTION_QUEUE is None or ANNOTATION_QUEUE is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI Workers are not initialized.",
        )

    job_id = uuid.uuid4().hex[:12]
    logger.info(f"[API][{job_id}] Received /scan request")

    # Step 1: Initialize job state and register detection future
    job_manager.create_job(job_id)
    detection_future = job_manager.register_detection_future(job_id)

    # Step 2: Acquire Input Media (Single Image vs Camera Stream)
    content_type = request.headers.get("content-type", "").lower()
    body_bytes = await request.body()

    is_single_image = ("image" in content_type) or (body_bytes.startswith(b"\xff\xd8") if len(body_bytes) >= 2 else False)

    if is_single_image and len(body_bytes) > 0:
        logger.info(f"[API][{job_id}] Processing single JPEG upload ({len(body_bytes)} bytes)")
        timestamp = datetime.now().strftime("capture_%Y%m%d_%H%M%S")
        filename = f"{timestamp}_{job_id}.jpg"
        media_path = settings.IMAGES_DIR / filename
        settings.IMAGES_DIR.mkdir(parents=True, exist_ok=True)
        media_path.write_bytes(body_bytes)

        relative_media_url = f"/image/{media_path.name}"
        # Same filename under image/analysis/images/
        settings.ANALYZED_IMAGES_DIR.mkdir(parents=True, exist_ok=True)
        annotated_output_path = settings.ANALYZED_IMAGES_DIR / filename
    else:
        logger.info(f"[API][{job_id}] Processing stream recording trigger")
        video_path = await camera_service.record_stream(duration=settings.RECORDING_DURATION_SEC)
        if video_path is None:
            job_manager.update_recording(job_id, "", success=False, error="Camera stream recording failed")
            logger.error(f"[API][{job_id}] Camera stream recording failed")
            return ScanResponse(
                success=False,
                job_id=job_id,
                status=DecisionStatus.REJECT,
                target_class="other",
                direction=DecisionDirection.NONE,
                detail="Camera stream recording failed",
            )

        media_path = video_path
        relative_media_url = f"/videos/{media_path.name}"
        annotated_output_path = settings.ANALYZED_DIR / f"{media_path.stem}_ai.mp4"

    job_manager.update_recording(job_id, relative_media_url, success=True)

    # Step 3: Enqueue Background Annotation (Fire & Forget, fully decoupled)
    ANNOTATION_QUEUE.put({
        "type": "annotate",
        "job_id": job_id,
        "video_path": str(media_path),
        "output_path": str(annotated_output_path),
    })
    logger.info(f"[API][{job_id}] Enqueued background annotation")

    # Step 4: Enqueue Fast Detection Job
    DETECTION_QUEUE.put({
        "type": "detect",
        "job_id": job_id,
        "video_path": str(media_path),
    })
    logger.info(f"[API][{job_id}] Enqueued detection job")

    # Step 5: Await Detection Result (Fast Path, max 15s timeout)
    try:
        detection_result = await job_manager.wait_for_detection(job_id, timeout=15.0)
    except Exception as exc:
        logger.error(f"[API][{job_id}] Detection failed or timed out: {exc}")
        job_manager.fail_detection(job_id, str(exc))
        return ScanResponse(
            success=False,
            job_id=job_id,
            status=DecisionStatus.REJECT,
            target_class="other",
            direction=DecisionDirection.NONE,
            video=relative_media_url,
            detail=f"Detection failed: {exc}",
        )

    # Step 6: Decision Service Evaluation
    decision = decision_service.evaluate(detection_result)
    job_manager.update_decision(job_id, decision)

    # Step 7: Return final AI Decision Response immediately to ESP32-CAM
    logger.info(f"[API][{job_id}] Returning decision: status={decision.status.value}, class={decision.target_class}, direction={decision.direction.value}")
    return ScanResponse(
        success=True,
        job_id=job_id,
        status=decision.status,
        target_class=decision.target_class,
        direction=decision.direction,
        video=relative_media_url,
    )


@router.get("/jobs/{job_id}", response_model=JobDetailResponse)
async def get_job_status(job_id: str):
    """Returns complete state of a job including background annotation progress."""
    job_detail = job_manager.get_job_detail(job_id)
    if not job_detail:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job '{job_id}' not found.",
        )
    return job_detail
