"""Production routes for Smart Cart AI inference (/scan, /health)."""
from __future__ import annotations

import logging
import time

import cv2
import numpy as np
from fastapi import APIRouter, Request, status
from fastapi.responses import JSONResponse

from app.core.model import predict_image
from app.core.schemas import ErrorResponse, HealthResponse, ScanResponse
from app.fleet.db import get_current_time, get_db_connection, _db_write_lock
import json

logger = logging.getLogger("SERVER")

router = APIRouter(tags=["Production Inference"])

# Live In-Memory Telemetry Cache updated via the Microbus stream
LATEST_BASKET_TELEMETRY: dict = {
    "dist": -1.0,
    "sw": {"co": 0, "cc": 1, "go": 0, "gc": 1, "bo": 0, "bc": 1},
    "state": "READY",
    "updated_at": 0.0
}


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
async def scan(request: Request):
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

    # Model inference
    try:
        top_id, top_class, top_conf, elapsed_ms, annotated_frame = predict_image(image, start_time)
        mode_tag = " (MOCK)" if logger.isEnabledFor(logging.DEBUG) else ""
        logger.info(
            f"[SCAN] {time.strftime('%Y-%m-%d %H:%M:%S')} | id={top_id} | class={top_class} | confidence={top_conf:.4f} | inference={elapsed_ms:.1f}ms{mode_tag}"
        )

        # ── Save Captured Image & Record AI Analytics ─────────────────────────
        try:
            from pathlib import Path
            import csv

            scans_dir = Path("data/scans")
            scans_dir.mkdir(parents=True, exist_ok=True)

            ts_str = time.strftime("%Y%m%d_%H%M%S")
            # 1. Save original raw image
            raw_filename = f"{ts_str}_{top_class.upper()}_raw.jpg"
            (scans_dir / raw_filename).write_bytes(raw_bytes)

            # 2. Save annotated image with bounding box & segmentation mask
            annotated_filename = f"{ts_str}_{top_class.upper()}_c{int(top_conf*100)}_annotated.jpg"
            annotated_path = scans_dir / annotated_filename
            if annotated_frame is not None:
                cv2.imwrite(str(annotated_path), annotated_frame)
            else:
                annotated_path.write_bytes(raw_bytes)

            # 3. Append to CSV ledger
            csv_file = scans_dir / "inference_history.csv"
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
                    f"{elapsed_ms:.1f}"
                ])
            logger.info(f"[SCAN] Saved annotated AI detection: {annotated_path}")
        except Exception as save_err:
            logger.warning(f"[SCAN] Failed to save image/csv log: {save_err}")

        # Single-Gateway: Touch fleet basket to keep it actively ONLINE on every scan/heartbeat
        try:
            now = get_current_time()
            client_ip = request.client.host if request.client else "192.168.137.214"
            with _db_write_lock:
                with get_db_connection() as conn:
                    cur = conn.cursor()
                    cur.execute(
                        "UPDATE baskets SET last_seen = ?, ip = ? WHERE id = 'SC-5368F0'",
                        (now, client_ip)
                    )
                    if top_class in ("can", "glass", "bottle"):
                        col_count = f"count_{top_class}"
                        cur.execute(
                            f"UPDATE baskets SET {col_count} = {col_count} + 1, last_item_class = ?, last_item_at = ? WHERE id = 'SC-5368F0'",
                            (top_class, now)
                        )
                        # Record event in live event stream
                        cur.execute(
                            "INSERT INTO basket_events (basket_id, ts, kind, value) VALUES ('SC-5368F0', ?, ?, 1)",
                            (now, f"item_{top_class}")
                        )
                    conn.commit()
        except Exception as db_err:
            logger.debug(f"[SCAN] Failed to touch fleet record: {db_err}")

        return ScanResponse(class_id=top_id, class_name=top_class, confidence=top_conf)
    except Exception as exc:
        logger.error(f"[SCAN] Internal inference error: {exc}", exc_info=True)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"error": f"Internal inference error: {exc}"},
        )
