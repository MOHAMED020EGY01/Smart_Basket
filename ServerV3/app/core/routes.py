"""Production routes for Smart Cart AI inference (/scan, /health)."""
from __future__ import annotations

import asyncio
import csv
import json
import logging
import time
from pathlib import Path

import cv2
import numpy as np
from fastapi import APIRouter, BackgroundTasks, Request, status
from fastapi.responses import JSONResponse

from app.core.config import core_settings
from app.core.model import predict_image
from app.core.schemas import ErrorResponse, HealthResponse, ScanResponse
from app.fleet.config import fleet_settings
from app.fleet.db import (
    _db_write_lock,
    get_bin_config,
    get_current_time,
    get_db_connection,
    get_door_fill_ratios,
)

logger = logging.getLogger("SERVER")

router = APIRouter(tags=["Production Inference"])

# Live In-Memory Telemetry Cache updated via the Microbus stream
# Protected by an asyncio.Lock to prevent race conditions under concurrent /scan requests
_telemetry_lock = asyncio.Lock()
LATEST_BASKET_TELEMETRY: dict = {
    "dist": -1.0,
    "sw": {"d1o": 0, "d1c": 1, "d2o": 0, "d2c": 1, "d3o": 0, "d3c": 1},
    "state": "READY",
    "updated_at": 0.0
}

# Default fallback basket_id when no X-Basket-Id header is provided by the CAM
# Override via fleet_settings or set NVS on the CAM via the SoftAP portal
_DEFAULT_BASKET_ID = getattr(fleet_settings, "DEFAULT_BASKET_ID", "SC-5368F0")


@router.get("/health", response_model=HealthResponse, status_code=status.HTTP_200_OK)
async def health():
    """Health check endpoint."""
    return HealthResponse(status="ok")


@router.post(
    "/scan",
    response_model=ScanResponse,
    status_code=status.HTTP_200_OK,
    responses={
        400: {"model": ErrorResponse, "description": "Bad or empty image"},
        500: {"model": ErrorResponse, "description": "Internal server error"},
    },
)
async def scan(request: Request, background_tasks: BackgroundTasks):
    """
    Classifies an uploaded image.
    Accepts:
    1. Raw JPEG body with Content-Type: image/jpeg (primary contract from ESP32-CAM).
    2. Multipart form upload (e.g. form field 'file' or 'image').
    """
    start_time = time.perf_counter()

    content_type = request.headers.get("content-type", "").lower()
    raw_bytes: bytes = b""

    try:
        if "multipart/form-data" in content_type:
            form = await request.form()
            file_obj = form.get("file") or form.get("image")
            if file_obj and hasattr(file_obj, "read"):
                raw_bytes = await file_obj.read()
            else:
                for value in form.values():
                    if hasattr(value, "read"):
                        raw_bytes = await value.read()
                        break
        else:
            raw_bytes = await request.body()
    except Exception as exc:
        logger.error(f"[SCAN] Failed to read request body: {exc}")
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"error": f"Failed to read request body: {exc}"},
        )

    # Ingest Microbus telemetry header if present
    telem_header = request.headers.get("x-basket-telemetry")
    if telem_header:
        try:
            parsed_telem = json.loads(telem_header)
            if isinstance(parsed_telem, dict):
                async with _telemetry_lock:
                    LATEST_BASKET_TELEMETRY.update(parsed_telem)
                    LATEST_BASKET_TELEMETRY["updated_at"] = time.time()
                logger.debug(f"[MICROBUS] Ingested telemetry: {parsed_telem}")
        except Exception as telem_err:
            logger.debug(f"[MICROBUS] Failed parsing telemetry header: {telem_err}")

    # Validate image bytes
    if not raw_bytes or len(raw_bytes) == 0:
        logger.warning("[SCAN] Received empty image body")
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"error": "Empty image body"},
        )

    # Verify that raw_bytes is a valid decodable image
    np_arr = np.frombuffer(raw_bytes, np.uint8)
    image = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
    if image is None or image.size == 0:
        logger.warning(f"[SCAN] Invalid image payload ({len(raw_bytes)} bytes)")
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"error": "Invalid or unreadable image data"},
        )

    # ── Resolve Basket Identity & Active Bin Configuration ───────────────
    basket_id = (
        request.headers.get("x-basket-id")
        or request.query_params.get("basket_id")
        or _DEFAULT_BASKET_ID
    ).strip().upper()

    bin_cfg = get_bin_config(basket_id)
    assigned_model = bin_cfg.get("model_name", "best.pt")

    # Model inference using the basket's assigned model
    try:
        door_mapping = bin_cfg.get("door_mapping", {}) or {}
        mapped_doors: dict[str, list[str]] = {}
        for door in ("door1", "door2", "door3"):
            mapped_class = door_mapping.get(door)
            if mapped_class:
                mapped_doors.setdefault(mapped_class, []).append(door)

        # Duplicate class assignments need the same fill-based tie-break as routing.
        fill_ratios: dict[str, float] | None = None
        if any(len(doors) > 1 for doors in mapped_doors.values()):
            fill_ratios = get_door_fill_ratios(basket_id)

        top_id, top_class, top_conf, elapsed_ms, annotated_frame, box_norm = predict_image(
            image,
            start_time,
            model_name=assigned_model,
            door_mapping=door_mapping,
            door_fill_ratios=fill_ratios,
        )
        mode_tag = " (MOCK)" if core_settings.MOCK else ""
        logger.info(
            f"[SCAN] {time.strftime('%Y-%m-%d %H:%M:%S')} | basket={basket_id} | model={assigned_model} | id={top_id} | class={top_class} | confidence={top_conf:.4f} | inference={elapsed_ms:.1f}ms{mode_tag}"
        )

        # ── Save Captured Image & Record AI Analytics (non-blocking background task) ─
        background_tasks.add_task(
            _save_scan_artifacts, raw_bytes, annotated_frame, top_class, top_id, top_conf, elapsed_ms, box_norm
        )

        # ── Server-Side Decision Engine (Applies Dynamic Bin Config) ─────────
        allowed_classes = set(bin_cfg.get("allowed_classes", []))
        conf_thresholds = bin_cfg.get("confidence_thresholds", {})
        default_th = float(bin_cfg.get("default_threshold", 0.75))

        req_th = float(conf_thresholds.get(top_class, default_th))
        candidate_doors = [
            door
            for door in ("door1", "door2", "door3")
            if door_mapping.get(door) == top_class
        ]
        is_allowed = top_class in allowed_classes and bool(candidate_doors)
        has_confidence = top_conf >= req_th

        if is_allowed and has_confidence and top_id != -1:
            if fill_ratios is None:
                fill_ratios = get_door_fill_ratios(basket_id)
            target_door = min(
                candidate_doors,
                key=lambda door: (fill_ratios.get(door, 0.0), int(door[-1])),
            )
            decision_action = "open"
        else:
            decision_action = "reject"
            target_door = None

        logger.info(
            f"[DECISION] basket={basket_id} | class={top_class} | conf={top_conf:.4f} (req>={req_th:.2f}) | allowed={is_allowed} -> ACTION={decision_action.upper()} | DOOR={target_door}"
        )

        # Single-Gateway: Touch fleet basket to keep it actively ONLINE on every scan/heartbeat
        try:
            now = get_current_time()
            client_ip = request.client.host if request.client else "192.168.137.214"
            with _db_write_lock:
                with get_db_connection() as conn:
                    cur = conn.cursor()
                    cur.execute(
                        "UPDATE baskets SET last_seen = ?, ip = ? WHERE id = ?",
                        (now, client_ip, basket_id)
                    )
                    door_opened = (target_door or "").lower().strip()
                    if decision_action == "open" and door_opened in ("door1", "door2", "door3"):
                        cur.execute(
                            f"UPDATE baskets SET count_{door_opened} = count_{door_opened} + 1, last_item_class = ?, last_item_at = ? WHERE id = ?",
                            (top_class, now, basket_id)
                        )
                        # Record event in live event stream
                        cur.execute(
                            "INSERT INTO basket_events (basket_id, ts, kind, value) VALUES (?, ?, ?, 1)",
                            (basket_id, now, f"item_{door_opened}")
                        )
                    elif decision_action == "reject":
                        cur.execute(
                            "UPDATE baskets SET count_reject = count_reject + 1, last_item_class = ?, last_item_at = ? WHERE id = ?",
                            (top_class, now, basket_id)
                        )
                        cur.execute(
                            "INSERT INTO basket_events (basket_id, ts, kind, value) VALUES (?, ?, 'reject', 1)",
                            (basket_id, now)
                        )
                    conn.commit()
        except Exception as db_err:
            logger.debug(f"[SCAN] Failed to touch fleet record: {db_err}")

        return ScanResponse(
            class_id=top_id,
            class_name=top_class,
            confidence=top_conf,
            action=decision_action,
            door=target_door,
        )
    except Exception as exc:
        logger.error(f"[SCAN] Internal inference error: {exc}", exc_info=True)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"error": f"Internal inference error: {exc}"},
        )


# ── Background task: saves raw image, annotated image, and CSV row ──────────────
def _save_scan_artifacts(
    raw_bytes: bytes,
    annotated_frame,
    top_class: str,
    top_id: int,
    top_conf: float,
    elapsed_ms: float,
    box_norm: tuple[float, float, float, float] | None = None,
) -> None:
    """Runs after the response is sent — no event-loop blocking.
    Organizes saved scans into 3 distinct folders under data/scans:
      1. Original/: Original unannotated camera images.
      2. Analysis/: Annotated images with bounding boxes/masks + inference CSV history.
      3. boost/<CLASS>/: Active learning dataset with images/ and labels/ subfolders.
         Supports dynamic classes (e.g. plastic, paper, cardboard, or future classes) automatically.
    """
    try:
        scans_dir = core_settings.BASE_DIR / "data" / "scans"
        original_dir = scans_dir / "Original"
        analysis_dir = scans_dir / "Analysis"
        boost_dir = scans_dir / "boost"

        original_dir.mkdir(parents=True, exist_ok=True)
        analysis_dir.mkdir(parents=True, exist_ok=True)

        ts_str = time.strftime("%Y%m%d_%H%M%S")
        class_name_upper = top_class.upper().strip()

        # 1. Save original raw JPEG into Original/
        raw_filename = f"{ts_str}_{class_name_upper}_raw.jpg"
        (original_dir / raw_filename).write_bytes(raw_bytes)

        # 2. Save annotated frame + CSV ledger into Analysis/
        annotated_filename = f"{ts_str}_{class_name_upper}_c{int(top_conf * 100)}_annotated.jpg"
        annotated_path = analysis_dir / annotated_filename
        if annotated_frame is not None:
            cv2.imwrite(str(annotated_path), annotated_frame)
        else:
            annotated_path.write_bytes(raw_bytes)

        csv_file = analysis_dir / "inference_history.csv"
        is_new = not csv_file.exists()
        with open(csv_file, mode="a", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            if is_new:
                writer.writerow(["Timestamp", "Raw_Image", "Annotated_Image", "Class_ID", "Class_Name", "Confidence", "Inference_Ms"])
            writer.writerow([
                time.strftime("%Y-%m-%d %H:%M:%S"),
                raw_filename,
                annotated_filename,
                top_id,
                top_class,
                f"{top_conf:.4f}",
                f"{elapsed_ms:.1f}",
            ])

        # 3. Dynamic boost dataset expansion: boost/<CLASS>/images and boost/<CLASS>/labels
        # Non-hardcoded: any valid detected class creates its respective directories automatically
        if top_id != -1 and class_name_upper not in ("OTHER", "NONE", ""):
            class_images_dir = boost_dir / class_name_upper / "images"
            class_labels_dir = boost_dir / class_name_upper / "labels"
            class_images_dir.mkdir(parents=True, exist_ok=True)
            class_labels_dir.mkdir(parents=True, exist_ok=True)

            boost_base = f"{ts_str}_{class_name_upper}"
            # Save raw image copy for training
            (class_images_dir / f"{boost_base}.jpg").write_bytes(raw_bytes)

            # Save YOLO formatted label: <class_id> <x_center> <y_center> <width> <height>
            label_file = class_labels_dir / f"{boost_base}.txt"
            if box_norm:
                xc, yc, w, h = box_norm
                label_line = f"{top_id} {xc:.6f} {yc:.6f} {w:.6f} {h:.6f}\n"
            else:
                label_line = f"{top_id} 0.500000 0.500000 0.500000 0.500000\n"
            label_file.write_text(label_line, encoding="utf-8")

        logger.info(f"[SCAN] Saved scan artifacts to Original, Analysis, and boost for {class_name_upper}")
    except Exception as save_err:
        logger.warning(f"[SCAN] Failed to save scan artifacts: {save_err}")
