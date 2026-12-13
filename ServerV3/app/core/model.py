"""YOLO inference worker and model loader for Smart Cart production server."""
from __future__ import annotations

import itertools
import logging
import random
import time
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import torch

from app.core.config import core_settings

logger = logging.getLogger("SERVER")

MODEL: Any = None
LOADED_MODELS: dict[str, Any] = {}
# Cache of class names read from checkpoints but not yet fully loaded into RAM
MODEL_CLASS_CACHE: dict[str, list[str]] = {}
MOCK_CLASSES = ["door1", "door2", "door3", "other"]
MOCK_CYCLE = itertools.cycle(MOCK_CLASSES)

# Door colors match the dashboard tokens in OpenCV BGR format.
# Defined at module level to avoid rebuilding on every inference call.
CLASS_COLORS_BGR: dict[str, tuple[int, int, int]] = {
    "door1":   (192, 101,  21),  # #1565C0
    "door2":   (143, 131,   0),  # #00838F
    "door3":   ( 50, 125,  46),  # #2E7D32
    "other":   (128, 128, 128),  # Grey
}


def _annotation_color_for_class(
    class_name: str,
    door_mapping: dict[str, str] | None = None,
    door_fill_ratios: dict[str, float] | None = None,
) -> tuple[int, int, int]:
    """Use the assigned door's dashboard color for a predicted class."""
    matching_doors = [
        door
        for door in ("door1", "door2", "door3")
        if door_mapping and door_mapping.get(door) == class_name
    ]
    if not matching_doors:
        return CLASS_COLORS_BGR.get(class_name, (0, 165, 255))

    target_door = min(
        matching_doors,
        key=lambda door: (
            (door_fill_ratios or {}).get(door, 0.0),
            int(door[-1]),
        ),
    )
    return CLASS_COLORS_BGR[target_door]


def _read_model_classes(model_path: Path) -> list[str]:
    """Reads a YOLO checkpoint's class names without GPU load or warm-up.
    Used by the discovery endpoint so the dashboard reflects the model's real
    output classes (e.g. can/glass/bottle) even before the model is loaded."""
    try:
        from ultralytics import YOLO

        peek = YOLO(str(model_path))
        names = getattr(peek, "names", None)
        if names:
            return [str(n).lower().strip() for n in names.values()]
    except Exception as exc:
        logger.warning(f"[MODEL] Could not read class names for '{model_path.name}': {exc}")
    return []


def get_available_models() -> list[dict[str, Any]]:
    """Scans MODEL_DIR and returns metadata of all available YOLO .pt models."""
    model_dir = core_settings.MODEL_DIR
    models: list[dict[str, Any]] = []

    if not model_dir.exists():
        return models

    default_name = core_settings.MODEL_PATH.name

    for f in sorted(model_dir.glob("*.pt")):
        is_default = (f.name == default_name)
        size_mb = round(f.stat().st_size / (1024 * 1024), 2)
        classes: list[str] = []

        if f.name in LOADED_MODELS and hasattr(LOADED_MODELS[f.name], "names"):
            classes = [str(n).lower().strip() for n in LOADED_MODELS[f.name].names.values()]
        elif f.name in MODEL_CLASS_CACHE:
            classes = MODEL_CLASS_CACHE[f.name]
        else:
            # Read the real class names from the checkpoint (no GPU load / warm-up).
            # MOCK mode skips disk loading entirely to stay lightweight.
            classes = [] if core_settings.MOCK else _read_model_classes(f)
            MODEL_CLASS_CACHE[f.name] = classes

        models.append({
            "name": f.name,
            "size_mb": size_mb,
            "classes": classes,
            "is_default": is_default,
            "is_loaded": f.name in LOADED_MODELS,
        })

    return models


def get_or_load_model(model_name: str | None = None) -> Any:
    """Retrieves a cached YOLO model from memory, or loads it on-demand."""
    global MODEL
    if core_settings.MOCK:
        return None

    target_name = (model_name or core_settings.MODEL_PATH.name).strip()
    if target_name in LOADED_MODELS:
        return LOADED_MODELS[target_name]

    # Resolve model file path
    target_path = core_settings.MODEL_DIR / target_name
    if not target_path.exists():
        logger.warning(
            f"[MODEL] Requested model '{target_name}' not found at {target_path}. Falling back to default."
        )
        if MODEL is not None:
            return MODEL
        target_path = core_settings.MODEL_PATH

    from ultralytics import YOLO

    # Enhanced CUDA detection with detailed logging
    cuda_available = torch.cuda.is_available()
    device = "cuda" if cuda_available else "cpu"
    
    if cuda_available:
        gpu_name = torch.cuda.get_device_name(0)
        gpu_memory = torch.cuda.get_device_properties(0).total_memory / (1024 ** 3)
        logger.info(
            f"[MODEL] CUDA detected: {gpu_name} ({gpu_memory:.1f} GB) | "
            f"CUDA Version: {torch.version.cuda}"
        )
    else:
        logger.warning(
            "[MODEL] CUDA not available. Running on CPU. "
            "For GPU acceleration, install PyTorch with CUDA support."
        )
    
    logger.info(f"[MODEL] Loading model '{target_path.name}' on {device.upper()}...")
    loaded_model = YOLO(str(target_path))
    loaded_model.to(device)

    # Warm-up inference with timing
    warm_start = time.perf_counter()
    dummy_frame = np.zeros((480, 640, 3), dtype=np.uint8)
    loaded_model.predict(
        source=dummy_frame, 
        conf=core_settings.INTERNAL_CONF, 
        verbose=False, 
        device=device
    )
    warm_elapsed = (time.perf_counter() - warm_start) * 1000.0
    
    LOADED_MODELS[target_path.name] = loaded_model
    if MODEL is None:
        MODEL = loaded_model

    logger.info(
        f"[MODEL] Model '{target_path.name}' ready on {device.upper()} | "
        f"Warm-up: {warm_elapsed:.1f}ms | Classes: {loaded_model.names}"
    )
    return loaded_model


def load_model() -> None:
    """Loads default best.pt YOLO model once at startup and performs warm-up inference."""
    global MODEL
    if core_settings.MOCK:
        logger.info("[INIT] Running in MOCK mode (MOCK=1). Model loading skipped.")
        return

    default_name = core_settings.MODEL_PATH.name
    MODEL = get_or_load_model(default_name)
    logger.info(f"[INIT] Default model ready: {default_name}")


def predict_image(
    image: np.ndarray,
    start_time: float,
    model_name: str | None = None,
    door_mapping: dict[str, str] | None = None,
    door_fill_ratios: dict[str, float] | None = None,
) -> tuple[int, str, float, float, np.ndarray | None, tuple[float, float, float, float] | None]:
    """Runs prediction on a decoded image frame using the requested or default YOLO model."""
    cls_to_id = {"door1": 0, "door2": 1, "door3": 2}

    if core_settings.MOCK:
        mock_class = next(MOCK_CYCLE)
        mock_id = cls_to_id.get(mock_class, -1)
        mock_conf = (
            round(random.uniform(0.75, 0.98), 4)
            if mock_class != "other"
            else round(random.uniform(0.10, 0.50), 4)
        )
        elapsed_ms = (time.perf_counter() - start_time) * 1000.0
        mock_box = (0.5, 0.5, 0.4, 0.6) if mock_class != "other" else None
        return mock_id, mock_class, mock_conf, elapsed_ms, image, mock_box

    active_model = get_or_load_model(model_name)
    if active_model is None:
        raise RuntimeError("No active model is initialized.")

    results = active_model.predict(source=image, conf=core_settings.INTERNAL_CONF, verbose=False)

    top_id = -1
    top_class = "other"
    top_conf = 0.0
    annotated_frame = None
    box_norm = None

    if results and len(results) > 0:
        res = results[0]

        if res.boxes is not None and len(res.boxes) > 0:
            boxes = res.boxes
            best_idx = int(np.argmax(boxes.conf.cpu().numpy()))
            raw_cls_id = int(boxes.cls[best_idx].item())
            top_conf = float(boxes.conf[best_idx].item())

            # Extract normalized xywhn for YOLO active learning dataset
            try:
                if hasattr(boxes, "xywhn") and boxes.xywhn is not None and len(boxes.xywhn) > best_idx:
                    xywhn = boxes.xywhn[best_idx].cpu().numpy()
                    box_norm = (float(xywhn[0]), float(xywhn[1]), float(xywhn[2]), float(xywhn[3]))
            except Exception as box_err:
                logger.debug(f"[MODEL] xywhn extraction error: {box_err}")

            raw_cls_name = ""
            if hasattr(active_model, "names") and raw_cls_id in active_model.names:
                raw_cls_name = str(active_model.names[raw_cls_id]).lower().strip()

            top_class = core_settings.CLASS_MAPPING.get(raw_cls_name, raw_cls_name if raw_cls_name else "other")
            top_id = cls_to_id.get(top_class, raw_cls_id)

            # Build the annotated frame using the matching dashboard door color.
            try:
                frame_copy = image.copy()
                box_color = _annotation_color_for_class(
                    top_class, door_mapping, door_fill_ratios
                )

                # 1. Draw segmentation mask if available
                if res.masks is not None and len(res.masks.data) > best_idx:
                    mask = res.masks.data[best_idx].cpu().numpy()
                    mask = cv2.resize(mask, (frame_copy.shape[1], frame_copy.shape[0]))
                    mask_bool = mask > 0.5
                    overlay = frame_copy.copy()
                    overlay[mask_bool] = box_color
                    # Alpha blend the mask (35% transparency)
                    cv2.addWeighted(overlay, 0.35, frame_copy, 0.65, 0, frame_copy)

                # 2. Draw bounding box with rounded look
                xyxy = boxes.xyxy[best_idx].cpu().numpy().astype(int)
                x1, y1, x2, y2 = xyxy
                cv2.rectangle(frame_copy, (x1, y1), (x2, y2), box_color, thickness=3)

                # 3. Draw stylish header label badge
                label_text = f"{top_class.upper()} {int(top_conf * 100)}%"
                font = cv2.FONT_HERSHEY_DUPLEX
                font_scale = 0.75
                font_thickness = 2
                (lbl_w, lbl_h), baseline = cv2.getTextSize(label_text, font, font_scale, font_thickness)

                # Background badge behind label (if too close to top edge, place inside box)
                pad = 6
                if y1 - lbl_h - (pad * 2) >= 0:
                    badge_y1 = y1 - lbl_h - (pad * 2)
                    badge_y2 = y1
                    text_y = y1 - pad - 2
                else:
                    badge_y1 = y1
                    badge_y2 = y1 + lbl_h + (pad * 2)
                    text_y = y1 + lbl_h + pad

                badge_x2 = min(frame_copy.shape[1], x1 + lbl_w + (pad * 2))
                cv2.rectangle(frame_copy, (x1, badge_y1), (badge_x2, badge_y2), box_color, -1)
                
                # All three dashboard door colors are dark enough for white text.
                text_color = (255, 255, 255)
                cv2.putText(frame_copy, label_text, (x1 + pad, text_y), font, font_scale, text_color, font_thickness, cv2.LINE_AA)

                annotated_frame = frame_copy
            except Exception as draw_err:
                logger.debug(f"[MODEL] custom draw error: {draw_err}")
                try:
                    annotated_frame = res.plot()
                except Exception:
                    annotated_frame = image.copy()
        else:
            annotated_frame = image.copy()

    top_conf = round(top_conf, 4)
    elapsed_ms = (time.perf_counter() - start_time) * 1000.0
    return top_id, top_class, top_conf, elapsed_ms, annotated_frame, box_norm
