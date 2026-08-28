"""Job state manager providing async coordination between HTTP handlers and workers."""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime
from typing import Any
from app.models.schemas import (
    DecisionResult,
    DetectionResult,
    JobDetailResponse,
    JobStatus,
    TaskStatus,
)

logger = logging.getLogger("JOB_MANAGER")


class JobManager:
    def __init__(self) -> None:
        self._jobs: dict[str, dict[str, Any]] = {}
        self._pending_detections: dict[str, asyncio.Future[DetectionResult]] = {}
        self._lock = asyncio.Lock()

    def create_job(self, job_id: str, video_path: str | None = None) -> dict[str, Any]:
        """Creates and registers a new job entry."""
        job_data = {
            "job_id": job_id,
            "overall_status": JobStatus.QUEUED.value,
            "recording_status": TaskStatus.PROCESSING.value,
            "detection_status": TaskStatus.QUEUED.value,
            "decision_status": TaskStatus.QUEUED.value,
            "annotation_status": TaskStatus.QUEUED.value,
            "decision": None,
            "detection": None,
            "video": video_path,
            "annotated_video": None,
            "error": None,
            "created_at": datetime.now().isoformat(),
            "completed_at": None,
        }
        self._jobs[job_id] = job_data
        logger.info(f"[JOB][{job_id}] Created job entry")
        return job_data

    def get_job(self, job_id: str) -> dict[str, Any] | None:
        """Retrieves raw job dictionary by ID."""
        return self._jobs.get(job_id)

    def get_job_detail(self, job_id: str) -> JobDetailResponse | None:
        """Retrieves typed JobDetailResponse by ID."""
        job = self._jobs.get(job_id)
        if not job:
            return None
        return JobDetailResponse(**job)

    def register_detection_future(self, job_id: str) -> asyncio.Future[DetectionResult]:
        """Registers an asyncio.Future for awaiting detection resolution."""
        loop = asyncio.get_running_loop()
        future: asyncio.Future[DetectionResult] = loop.create_future()
        self._pending_detections[job_id] = future
        return future

    async def wait_for_detection(self, job_id: str, timeout: float = 15.0) -> DetectionResult:
        """Awaits detection resolution for a job with timeout."""
        future = self._pending_detections.get(job_id)
        if not future:
            raise KeyError(f"No pending detection future registered for job_id {job_id}")

        try:
            result = await asyncio.wait_for(future, timeout=timeout)
            return result
        except asyncio.TimeoutError:
            logger.error(f"[JOB][{job_id}] Detection timeout exceeded ({timeout}s)")
            raise
        finally:
            self._pending_detections.pop(job_id, None)

    def resolve_detection(self, job_id: str, result: DetectionResult) -> None:
        """Called when detection worker completes successfully."""
        job = self._jobs.get(job_id)
        if job:
            job["detection_status"] = TaskStatus.COMPLETED.value
            job["detection"] = result.model_dump(by_alias=True)

        future = self._pending_detections.get(job_id)
        if future and not future.done():
            future.set_result(result)

    def fail_detection(self, job_id: str, error_msg: str) -> None:
        """Called when detection worker fails."""
        job = self._jobs.get(job_id)
        if job:
            job["detection_status"] = TaskStatus.FAILED.value
            job["error"] = error_msg

        future = self._pending_detections.get(job_id)
        if future and not future.done():
            future.set_exception(RuntimeError(error_msg))

    def update_decision(self, job_id: str, decision: DecisionResult) -> None:
        """Updates job state with final decision and overall status."""
        job = self._jobs.get(job_id)
        if not job:
            return

        job["decision_status"] = TaskStatus.COMPLETED.value
        job["decision"] = decision.model_dump(by_alias=True)
        job["overall_status"] = decision.status.value

    def update_recording(self, job_id: str, video_path: str, success: bool, error: str | None = None) -> None:
        """Updates recording status."""
        job = self._jobs.get(job_id)
        if not job:
            return

        if success:
            job["recording_status"] = TaskStatus.COMPLETED.value
            job["video"] = video_path
        else:
            job["recording_status"] = TaskStatus.FAILED.value
            job["overall_status"] = JobStatus.FAILED.value
            job["error"] = error or "Recording failed"

    def update_annotation(self, job_id: str, success: bool, annotated_video: str | None = None, error: str | None = None) -> None:
        """Updates annotation worker result without impacting detection decision."""
        job = self._jobs.get(job_id)
        if not job:
            return

        if success:
            job["annotation_status"] = TaskStatus.COMPLETED.value
            job["annotated_video"] = annotated_video
            job["completed_at"] = datetime.now().isoformat()
            logger.info(f"[JOB][{job_id}] Annotation completed: {annotated_video}")
        else:
            job["annotation_status"] = TaskStatus.FAILED.value
            if not job.get("error"):
                job["error"] = f"Annotation error: {error}"
            logger.warning(f"[JOB][{job_id}] Annotation failed: {error}")


job_manager = JobManager()
