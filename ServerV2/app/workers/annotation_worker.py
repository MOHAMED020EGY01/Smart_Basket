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
    target_classes: set[str] | None = None,
) -> None:
    """
    Main loop for Annotation Worker process.
    - Loads YOLOE segmentation model once into memory.
    - Sequential processing from annotation queue.
    - Renders segmentation mask overlays and saves annotated image/video.
    - Exports YOLO label files to labels/<same_name>.txt.
    - Emits annotation completion/failure payload to result_queue.
    """
    print(f"[ANNOTATION] Worker starting with model: {model_path}")
    try:
        model = YOLO(model_path)
        print(f"[ANNOTATION] Model loaded successfully ({getattr(model, 'task', 'vision')}). Class count: {len(model.names)}")
    except Exception as exc:
        print(f"[ANNOTATION] FATAL: Failed to load model {model_path}: {exc}")
        return

    # Build mapping from model class ID -> canonical target class name ('bubble tea', 'glass')
    id_to_target: dict[int, str] = {}
    if target_classes:
        for cid, cname in model.names.items():
            cname_lower = cname.lower().strip()
            if cname_lower in target_classes:
                id_to_target[cid] = cname_lower
            elif "bubble tea" in target_classes and cname_lower == "bubble tea":
                id_to_target[cid] = "bubble tea"
            elif "glass" in target_classes and (cname_lower == "glass" or cname_lower.endswith(" glass") or cname_lower.startswith("glass ")):
                if cname_lower not in ("glasses", "sunglasses", "3d glasses", "aviator sunglasses"):
                    id_to_target[cid] = "glass"

    target_cids = list(id_to_target.keys()) if id_to_target else None

    while True:
        try:
            job = job_queue.get()
            if job is None:
                print("[ANNOTATION] Received shutdown sentinel. Exiting worker.")
                break

            job_id: str = job["job_id"]
            video_path = Path(job["video_path"])
            output_path = Path(job["output_path"])

            print(f"[ANNOTATION][{job_id}] Rendering annotated media from {video_path.name}")

            if not video_path.exists():
                err_msg = f"Input media not found: {video_path}"
                print(f"[ANNOTATION][{job_id}] Error: {err_msg}")
                result_queue.put({
                    "type": "annotation_failed",
                    "job_id": job_id,
                    "error": err_msg,
                })
                continue

            # If input is an image file, annotate and save single image + YOLO labels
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
                predict_kwargs: dict[str, Any] = {
                    "source": frame,
                    "conf": confidence,
                    "verbose": False,
                }
                if target_cids:
                    predict_kwargs["classes"] = target_cids

                results = model.predict(**predict_kwargs)
                
                # 1. Save annotated image with segmentation masks and bounding boxes
                annotated_frame = results[0].plot()
                cv2.imwrite(str(output_path), annotated_frame)

                # 2. Save YOLO detection/segmentation labels to image/analysis/labels/<same_name>.txt
                label_dir = output_path.parent.parent / "labels"
                label_dir.mkdir(parents=True, exist_ok=True)
                label_file = label_dir / f"{output_path.stem}.txt"

                label_lines = []
                res = results[0]
                if res.boxes is not None and len(res.boxes) > 0:
                    has_masks = res.masks is not None and len(res.masks) == len(res.boxes)
                    for idx, box in enumerate(res.boxes):
                        cls_id = int(box.cls[0])
                        conf = float(box.conf[0])

                        # If segmentation mask coordinates are available (normalized polygon xyn)
                        if has_masks and hasattr(res.masks, "xyn") and len(res.masks.xyn) > idx:
                            poly = res.masks.xyn[idx]
                            coords_str = " ".join(f"{pt[0]:.6f} {pt[1]:.6f}" for pt in poly)
                            label_lines.append(f"{cls_id} {coords_str}")
                        # Fallback to normalized bounding box format: class_id xc yc w h conf
                        elif hasattr(box, "xywhn") and len(box.xywhn[0]) >= 4:
                            xc, yc, bw, bh = (
                                float(box.xywhn[0][0]),
                                float(box.xywhn[0][1]),
                                float(box.xywhn[0][2]),
                                float(box.xywhn[0][3]),
                            )
                            label_lines.append(f"{cls_id} {xc:.6f} {yc:.6f} {bw:.6f} {bh:.6f} {conf:.4f}")
                        else:
                            label_lines.append(f"{cls_id} {conf:.4f}")

                label_file.write_text("\n".join(label_lines), encoding="utf-8")

                if output_path.exists() and output_path.stat().st_size > 0:
                    result_queue.put({
                        "type": "annotation_completed",
                        "job_id": job_id,
                        "annotated_video": str(output_path),
                    })
                    print(f"[ANNOTATION][{job_id}] Successfully generated: {output_path.name} & {label_file.name}")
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

                    vid_kwargs: dict[str, Any] = {
                        "source": frame,
                        "conf": confidence,
                        "verbose": False,
                    }
                    if target_cids:
                        vid_kwargs["classes"] = target_cids

                    results = model.predict(**vid_kwargs)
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
