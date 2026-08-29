"""Dedicated multiprocessing worker for fast YOLO11 detection."""
from __future__ import annotations

import logging
import multiprocessing as mp
from collections import defaultdict
from pathlib import Path
from typing import Any
from ultralytics import YOLO

logger = logging.getLogger("DETECTION_WORKER")


def detection_worker_main(
    job_queue: mp.Queue,
    result_queue: mp.Queue,
    model_path: str,
    confidence: float,
    min_detected_frames: int,
    target_classes: set[str],
) -> None:
    """
    Main loop for Detection Worker process.
    - Loads YOLO11 model once into memory.
    - Sequential processing from job_queue.
    - Emits DetectionResult payload to result_queue.
    """
    print(f"[DETECTION] Worker starting with model: {model_path}")
    try:
        model = YOLO(model_path)
        print(f"[DETECTION] Model loaded successfully. Class mapping: {model.names}")
    except Exception as exc:
        print(f"[DETECTION] FATAL: Failed to load model {model_path}: {exc}")
        # Send fatal failure notification for pending jobs if any
        return

    while True:
        try:
            job = job_queue.get()
            if job is None:
                print("[DETECTION] Received shutdown sentinel. Exiting worker.")
                break

            job_id: str = job["job_id"]
            video_path = Path(job["video_path"])

            print(f"[DETECTION][{job_id}] Processing video: {video_path}")

            if not video_path.exists():
                err_msg = f"Video file not found: {video_path}"
                print(f"[DETECTION][{job_id}] Error: {err_msg}")
                result_queue.put({
                    "type": "detection_failed",
                    "job_id": job_id,
                    "error": err_msg,
                })
                continue

            # Run YOLO stream prediction on video
            class_frame_counts: dict[str, int] = defaultdict(int)
            class_max_conf: dict[str, float] = defaultdict(float)
            total_frames = 0

            results = model.predict(
                source=str(video_path),
                conf=confidence,
                stream=True,
                verbose=False,
            )

            for result in results:
                total_frames += 1
                if result.boxes is None or len(result.boxes) == 0:
                    continue

                frame_seen_classes: set[str] = set()

                for box in result.boxes:
                    conf = float(box.conf[0])
                    class_id = int(box.cls[0])
                    class_name = str(model.names.get(class_id, "")).strip().lower()

                    if class_name not in target_classes:
                        continue

                    if conf < confidence:
                        continue

                    frame_seen_classes.add(class_name)
                    if conf > class_max_conf[class_name]:
                        class_max_conf[class_name] = conf

                for c in frame_seen_classes:
                    class_frame_counts[c] += 1

            # Determine dominant target class meeting threshold
            # For single-image input (total_frames == 1), threshold is 1 detection; for video, min_detected_frames
            effective_min_frames = 1 if total_frames <= 1 else min_detected_frames
            valid_targets = [
                c for c, count in class_frame_counts.items()
                if count >= effective_min_frames
            ]

            if valid_targets:
                # Pick the target class with highest frame count or confidence
                primary_class = max(valid_targets, key=lambda c: (class_frame_counts[c], class_max_conf[c]))
                detected = True
                frames = class_frame_counts[primary_class]
                best_confidence = round(class_max_conf[primary_class], 4)
            else:
                primary_class = "other"
                detected = False
                frames = max(class_frame_counts.values()) if class_frame_counts else 0
                best_confidence = round(max(class_max_conf.values()), 4) if class_max_conf else 0.0

            result_payload = {
                "type": "detection_completed",
                "job_id": job_id,
                "detected": detected,
                "class": primary_class,
                "classes": sorted(list(class_frame_counts.keys())),
                "frames": frames,
                "total_frames": total_frames,
                "confidence": best_confidence,
            }

            result_queue.put(result_payload)
            print(f"[DETECTION][{job_id}] Completed: detected={detected}, class={primary_class}, frames={frames}/{total_frames}, conf={best_confidence}")

        except Exception as exc:
            print(f"[DETECTION][{job_id if 'job_id' in locals() else 'unknown'}] Error: {exc}")
            result_queue.put({
                "type": "detection_failed",
                "job_id": job.get("job_id", "unknown") if isinstance(job, dict) else "unknown",
                "error": str(exc),
            })
