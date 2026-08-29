"""Dedicated multiprocessing worker for asynchronous video annotation."""
from __future__ import annotations

import logging
import multiprocessing as mp
from pathlib import Path
import cv2
from ultralytics import YOLO

logger = logging.getLogger("ANNOTATION_WORKER")


def annotation_worker_main(
    job_queue: mp.Queue,
    result_queue: mp.Queue,
    model_path: str,
    confidence: float,
) -> None:
    """
    Main loop for Annotation Worker process.
    - Loads YOLO11 model once into memory.
    - Sequential processing from annotation queue.
    - Renders bounding boxes and saves annotated MP4.
    - Emits annotation completion/failure payload to result_queue.
    """
    print(f"[ANNOTATION] Worker starting with model: {model_path}")
    try:
        model = YOLO(model_path)
        print(f"[ANNOTATION] Model loaded successfully")
    except Exception as exc:
        print(f"[ANNOTATION] FATAL: Failed to load model {model_path}: {exc}")
        return

    while True:
        try:
            job = job_queue.get()
            if job is None:
                print("[ANNOTATION] Received shutdown sentinel. Exiting worker.")
                break

            job_id: str = job["job_id"]
            video_path = Path(job["video_path"])
            output_path = Path(job["output_path"])

            print(f"[ANNOTATION][{job_id}] Rendering annotated video from {video_path.name}")

            if not video_path.exists():
                err_msg = f"Input video not found: {video_path}"
                print(f"[ANNOTATION][{job_id}] Error: {err_msg}")
                result_queue.put({
                    "type": "annotation_failed",
                    "job_id": job_id,
                    "error": err_msg,
                })
                continue

            # If input is an image file, annotate and save single image
            if video_path.suffix.lower() in [".jpg", ".jpeg", ".png"]:
                frame = cv2.imread(str(video_path))
                if frame is None:
                    err_msg = f"Unable to read image: {video_path}"
                    result_queue.put({
                        "type": "annotation_failed",
                        "job_id": job_id,
                        "error": err_msg,
                    })
                    continue

                output_path.parent.mkdir(parents=True, exist_ok=True)
                results = model.predict(source=frame, conf=confidence, verbose=False)
                annotated_frame = results[0].plot()
                cv2.imwrite(str(output_path), annotated_frame)

                if output_path.exists() and output_path.stat().st_size > 0:
                    result_queue.put({
                        "type": "annotation_completed",
                        "job_id": job_id,
                        "annotated_video": str(output_path),
                    })
                    print(f"[ANNOTATION][{job_id}] Successfully generated annotated image: {output_path.name}")
                else:
                    result_queue.put({
                        "type": "annotation_failed",
                        "job_id": job_id,
                        "error": "Annotated image output was not created or empty",
                    })
                continue

            capture = cv2.VideoCapture(str(video_path))
            if not capture.isOpened():
                err_msg = f"Unable to open video: {video_path}"
                result_queue.put({
                    "type": "annotation_failed",
                    "job_id": job_id,
                    "error": err_msg,
                })
                continue

            fps = capture.get(cv2.CAP_PROP_FPS)
            if not fps or fps <= 0:
                fps = 15.0

            width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
            height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))

            if width <= 0 or height <= 0:
                capture.release()
                result_queue.put({
                    "type": "annotation_failed",
                    "job_id": job_id,
                    "error": "Invalid video dimensions",
                })
                continue

            output_path.parent.mkdir(parents=True, exist_ok=True)
            fourcc = cv2.VideoWriter_fourcc(*"mp4v")
            writer = cv2.VideoWriter(
                str(output_path),
                fourcc,
                fps,
                (width, height),
            )

            if not writer.isOpened():
                capture.release()
                result_queue.put({
                    "type": "annotation_failed",
                    "job_id": job_id,
                    "error": f"Unable to create output video writer: {output_path}",
                })
                continue

            try:
                while True:
                    success, frame = capture.read()
                    if not success:
                        break

                    results = model.predict(
                        source=frame,
                        conf=confidence,
                        verbose=False,
                    )
                    annotated_frame = results[0].plot()
                    writer.write(annotated_frame)

            finally:
                capture.release()
                writer.release()

            if output_path.exists() and output_path.stat().st_size > 0:
                result_queue.put({
                    "type": "annotation_completed",
                    "job_id": job_id,
                    "annotated_video": str(output_path),
                })
                print(f"[ANNOTATION][{job_id}] Successfully generated: {output_path.name}")
            else:
                result_queue.put({
                    "type": "annotation_failed",
                    "job_id": job_id,
                    "error": "Annotated video output was not created or empty",
                })

        except Exception as exc:
            print(f"[ANNOTATION][{job_id if 'job_id' in locals() else 'unknown'}] Error: {exc}")
            result_queue.put({
                "type": "annotation_failed",
                "job_id": job.get("job_id", "unknown") if isinstance(job, dict) else "unknown",
                "error": str(exc),
            })
