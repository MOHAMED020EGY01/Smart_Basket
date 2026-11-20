"""YOLO inference worker and model loader for Smart Cart production server."""
from __future__ import annotations

import itertools
import logging
import random
import time
from typing import Any

import cv2
import numpy as np
import torch

from app.core.config import core_settings

logger = logging.getLogger("SERVER")

MODEL: Any = None
MOCK_CLASSES = ["can", "glass", "bottle", "other"]
MOCK_CYCLE = itertools.cycle(MOCK_CLASSES)


def load_model() -> None:
    """Loads best.pt YOLO model once at startup and performs warm-up inference."""
    global MODEL
    if core_settings.MOCK:
        logger.info("[INIT] Running in MOCK mode (MOCK=1). Model loading skipped.")
        return

    model_path = core_settings.MODEL_PATH
    if not model_path.exists():
        logger.error(f"[INIT] Model weights not found at {model_path}!")
        raise FileNotFoundError(f"Model weights not found at {model_path}")

    logger.info(f"[INIT] Loading YOLO model from {model_path}...")
    from ultralytics import YOLO

    device = "cuda" if torch.cuda.is_available() else "cpu"
    logger.info(f"[INIT] Selected compute device: {device.upper()}")

    model = YOLO(str(model_path))
    model.to(device)

    # Class validation
    model_classes = {str(name).lower().strip() for name in model.names.values()}
    logger.info(f"[INIT] Model loaded ({getattr(model, 'task', 'vision')}). Names: {model.names}")

    # Warm-up inference
    dummy_frame = np.zeros((480, 640, 3), dtype=np.uint8)
    t0 = time.perf_counter()
    model.predict(source=dummy_frame, conf=core_settings.INTERNAL_CONF, verbose=False, device=device)
    warmup_ms = (time.perf_counter() - t0) * 1000.0
    logger.info(f"[INIT] Model warm-up completed in {warmup_ms:.1f}ms on {device.upper()}.")

    MODEL = model


def predict_image(image: np.ndarray, start_time: float) -> tuple[int, str, float, float, np.ndarray | None]:
    """Runs prediction on a decoded image frame and returns (class_id, class_name, confidence, elapsed_ms, annotated_frame)."""
    cls_to_id = {"can": 0, "glass": 1, "bottle": 2}

    if core_settings.MOCK:
        mock_class = next(MOCK_CYCLE)
        mock_id = cls_to_id.get(mock_class, -1)
        mock_conf = (
            round(random.uniform(0.75, 0.98), 4)
            if mock_class != "other"
            else round(random.uniform(0.10, 0.50), 4)
        )
        elapsed_ms = (time.perf_counter() - start_time) * 1000.0
        return mock_id, mock_class, mock_conf, elapsed_ms, image

    if MODEL is None:
        raise RuntimeError("Model is not initialized.")

    results = MODEL.predict(source=image, conf=core_settings.INTERNAL_CONF, verbose=False)

    top_id = -1
    top_class = "other"
    top_conf = 0.0
    annotated_frame = None

    # Custom exact color palette per class in OpenCV BGR format:
    # CAN: Deep Blue (255, 0, 0)
    # GLASS: Light Cyan/Sky Blue (255, 242, 0)
    # BOTTLE: Green (0, 255, 0)
    CLASS_COLORS_BGR = {
        "can": (255, 0, 0),
        "glass": (255, 242, 0),
        "bottle": (0, 255, 0),
        "other": (128, 128, 128),
    }

    if results and len(results) > 0:
        res = results[0]

        if res.boxes is not None and len(res.boxes) > 0:
            boxes = res.boxes
            best_idx = int(np.argmax(boxes.conf.cpu().numpy()))
            raw_cls_id = int(boxes.cls[best_idx].item())
            top_conf = float(boxes.conf[best_idx].item())

            raw_cls_name = ""
            if hasattr(MODEL, "names") and raw_cls_id in MODEL.names:
                raw_cls_name = str(MODEL.names[raw_cls_id]).lower().strip()

            top_class = core_settings.CLASS_MAPPING.get(raw_cls_name, "other")
            top_id = cls_to_id.get(top_class, -1)

            # Build custom high-quality annotated frame with user exact colors
            try:
                frame_copy = image.copy()
                box_color = CLASS_COLORS_BGR.get(top_class, (0, 165, 255))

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
                
                # Text contrast (dark for glass cyan, white for blue/green)
                text_color = (0, 0, 0) if top_class == "glass" else (255, 255, 255)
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
    return top_id, top_class, top_conf, elapsed_ms, annotated_frame
