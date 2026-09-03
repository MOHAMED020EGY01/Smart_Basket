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
    class_output_mapping: dict[str, str] | None = None,
) -> None:
    """
    Main loop for Detection Worker process.
    - Loads YOLOE segmentation model once into memory.
    - Sequential processing from job_queue.
    - Evaluates all detected objects per image/video frame deterministically.
    - Emits DetectionResult payload to result_queue with application layer class mapping.
    """
    print(f"[DETECTION] Worker starting with model: {model_path}")
    try:
        model = YOLO(model_path)
        print(f"[DETECTION] Model loaded successfully ({getattr(model, 'task', 'vision')}). Class count: {len(model.names)}")
    except Exception as exc:
        print(f"[DETECTION] FATAL: Failed to load model {model_path}: {exc}")
        return

    # Build mapping from model class ID -> canonical target class name ('bubble tea', 'glass')
    id_to_target: dict[int, str] = {}
    for cid, cname in model.names.items():
        cname_lower = cname.lower().strip()
        if cname_lower in target_classes:
            id_to_target[cid] = cname_lower
        elif "bubble tea" in target_classes and cname_lower == "bubble tea":
            id_to_target[cid] = "bubble tea"
        elif "glass" in target_classes and (cname_lower == "glass" or cname_lower.endswith(" glass") or cname_lower.startswith("glass ")):
            if cname_lower not in ("glasses", "sunglasses", "3d glasses", "aviator sunglasses"):
                id_to_target[cid] = "glass"

    target_cids = list(id_to_target.keys())
    print(f"[DETECTION] Filtered target class IDs ({len(target_cids)}): {id_to_target}")

    while True:
        try:
            job = job_queue.get()
            if job is None:
                print("[DETECTION] Received shutdown sentinel. Exiting worker.")
                break

            job_id: str = job["job_id"]
            video_path = Path(job["video_path"])

            print(f"[DETECTION][{job_id}] Processing: {video_path.name}")

            if not video_path.exists():
                err_msg = f"Media file not found: {video_path}"
                print(f"[DETECTION][{job_id}] Error: {err_msg}")
                result_queue.put({
                    "type": "detection_failed",
                    "job_id": job_id,
                    "error": err_msg,
                })
                continue

            # Run YOLO stream prediction on image or video
            class_frame_counts: dict[str, int] = defaultdict(int)
            class_instance_counts: dict[str, int] = defaultdict(int)
            class_max_conf: dict[str, float] = defaultdict(float)
            class_box_areas: dict[str, float] = defaultdict(float)
            total_frames = 0

            predict_kwargs: dict[str, Any] = {
                "source": str(video_path),
                "conf": confidence,
                "stream": True,
                "verbose": False,
            }
            if target_cids:
                predict_kwargs["classes"] = target_cids

            results = model.predict(**predict_kwargs)

            for result in results:
                total_frames += 1
                if result.boxes is None or len(result.boxes) == 0:
                    continue

                frame_seen_classes: set[str] = set()

                for idx, box in enumerate(result.boxes):
                    conf = float(box.conf[0])
                    class_id = int(box.cls[0])
                    raw_name = str(model.names.get(class_id, "")).strip().lower()

                    # Match canonical target class
                    class_name = None
                    if raw_name in target_classes:
                        class_name = raw_name
                    elif "bubble tea" in target_classes and raw_name == "bubble tea":
                        class_name = "bubble tea"
                    elif "glass" in target_classes and (raw_name == "glass" or raw_name.endswith(" glass") or raw_name.startswith("glass ")):
                        if raw_name not in ("glasses", "sunglasses", "3d glasses", "aviator sunglasses"):
                            class_name = "glass"

                    if not class_name or class_name not in target_classes:
                        continue

                    if conf < confidence:
                        continue

                    frame_seen_classes.add(class_name)
                    class_instance_counts[class_name] += 1

                    if conf > class_max_conf[class_name]:
                        class_max_conf[class_name] = conf

                    # Compute area: use segmentation mask pixel count if available, otherwise bounding box area
                    seg_area = 0.0
                    if result.masks is not None and len(result.masks) > idx:
                        try:
                            mask_tensor = result.masks.data[idx]
                            seg_area = float(mask_tensor.sum().item())
                        except Exception:
                            seg_area = 0.0

                    if seg_area > 0:
                        class_box_areas[class_name] += seg_area
                    elif hasattr(box, "xywh") and len(box.xywh[0]) >= 4:
                        w, h = float(box.xywh[0][2]), float(box.xywh[0][3])
                        class_box_areas[class_name] += (w * h)

                for c in frame_seen_classes:
                    class_frame_counts[c] += 1

            # Determine dominant target class meeting threshold
            # For single-image input (total_frames <= 1), threshold is >= 1 detection; for video, min_detected_frames
            effective_min_frames = 1 if total_frames <= 1 else min_detected_frames
            valid_targets = [
                c for c, count in class_frame_counts.items()
                if count >= effective_min_frames
            ]

            if valid_targets:
                # Deterministic multi-object priority:
                # 1. Total qualifying instances detected
                # 2. Maximum detection confidence
                # 3. Total bounding box area
                primary_class = max(
                    valid_targets,
                    key=lambda c: (
                        class_instance_counts[c],
                        class_max_conf[c],
                        class_box_areas[c],
                    ),
                )
                detected = True
                frames = class_instance_counts[primary_class] if total_frames <= 1 else class_frame_counts[primary_class]
                best_confidence = round(class_max_conf[primary_class], 4)
            else:
                primary_class = "other"
                detected = False
                frames = max(class_instance_counts.values()) if class_instance_counts else 0
                best_confidence = round(max(class_max_conf.values()), 4) if class_max_conf else 0.0

            mapping = class_output_mapping or {}
            mapped_primary_class = mapping.get(primary_class, primary_class)
            mapped_classes = sorted(list({mapping.get(c, c) for c in class_frame_counts.keys()}))

            result_payload = {
                "type": "detection_completed",
                "job_id": job_id,
                "detected": detected,
                "class": mapped_primary_class,
                "classes": mapped_classes,
                "frames": frames,
                "total_frames": total_frames,
                "confidence": best_confidence,
            }

            result_queue.put(result_payload)
            print(f"[DETECTION][{job_id}] Completed: detected={detected}, raw_class={primary_class} -> class={mapped_primary_class}, frames={frames}/{total_frames}, conf={best_confidence}")

        except Exception as exc:
            print(f"[DETECTION][{job_id if 'job_id' in locals() else 'unknown'}] Error: {exc}")
            result_queue.put({
                "type": "detection_failed",
                "job_id": job.get("job_id", "unknown") if isinstance(job, dict) else "unknown",
                "error": str(exc),
            })

