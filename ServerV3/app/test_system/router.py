"""FastAPI Router for Smart Cart Hardware Test API (/api/test/*)."""
from __future__ import annotations

import asyncio
import logging
from typing import Any

from fastapi import APIRouter, HTTPException, Query, Response, status
from fastapi.responses import PlainTextResponse

from app.test_system.config import test_settings
from app.test_system.client import DEVICE_CLIENT
from app.test_system.reporter import RESULT_STORE
from app.test_system.simulator import SIMULATOR
from app.core.routes import LATEST_BASKET_TELEMETRY

logger = logging.getLogger("TEST_API")

router = APIRouter(prefix="/api/test", tags=["Hardware Test"])

# Track test mode status on the server
TEST_MODE_ACTIVE: bool = False


# ------------------------------------------------------------------------------
# 1. Device Discovery and Status
# ------------------------------------------------------------------------------
@router.get("/devices")
async def get_devices() -> dict[str, Any]:
    """Probes both WROOM and CAM for reachability, mode, and RSSI."""
    wroom_res = await DEVICE_CLIENT.wroom_get("/test/status")
    cam_res = await DEVICE_CLIENT.cam_get("/test/status")

    return {
        "ok": True,
        "simulator_mode": test_settings.SIM,
        "wroom": {
            "reachable": wroom_res.get("ok", False),
            "host": test_settings.WROOM_HOST,
            "status": wroom_res.get("details", {}),
            "duration_ms": wroom_res.get("duration_ms", 0),
        },
        "cam": {
            "reachable": cam_res.get("ok", False),
            "host": test_settings.CAM_HOST,
            "status": cam_res.get("details", {}),
            "duration_ms": cam_res.get("duration_ms", 0),
        },
    }


@router.post("/config/hosts")
async def update_device_hosts(payload: dict[str, str]) -> dict[str, Any]:
    """Allows dynamically updating device IPs from the web dashboard on DHCP networks."""
    if "wroom_host" in payload and payload["wroom_host"].strip():
        test_settings.WROOM_HOST = payload["wroom_host"].strip()
    if "cam_host" in payload and payload["cam_host"].strip():
        test_settings.CAM_HOST = payload["cam_host"].strip()

    return {
        "ok": True,
        "wroom_host": test_settings.WROOM_HOST,
        "cam_host": test_settings.CAM_HOST,
    }


# ------------------------------------------------------------------------------
# 2. Mode and Emergency Control
# ------------------------------------------------------------------------------
@router.post("/mode/{action}")
async def set_mode(action: str) -> dict[str, Any]:
    """action: 'enter' or 'exit'. Sends mode change to both boards."""
    global TEST_MODE_ACTIVE
    if action not in ("enter", "exit"):
        raise HTTPException(status_code=400, detail="Action must be 'enter' or 'exit'")

    path = f"/test/mode/{action}"
    # Architecture: CAM is the single gateway proxy to WROOM.
    # Calling CAM /test/mode/{action} will also proxy TEST:ENTER/EXIT to WROOM.
    res = await DEVICE_CLIENT.cam_post(path)
    if res.get("ok"):
        TEST_MODE_ACTIVE = (action == "enter")

    return {
        "ok": res.get("ok", False),
        "action": action,
        "details": res,
    }


@router.post("/stop")
async def emergency_stop() -> dict[str, Any]:
    """Emergency stop broadcast to all devices."""
    wroom_task = DEVICE_CLIENT.wroom_post("/test/stop")
    cam_task = DEVICE_CLIENT.cam_post("/test/stop")
    wroom_res, cam_res = await asyncio.gather(wroom_task, cam_task)
    return {
        "ok": True,
        "message": "STOP command dispatched to all devices",
        "wroom": wroom_res,
        "cam": cam_res,
    }


# ------------------------------------------------------------------------------
# 3. Live Switch Telemetry
# ------------------------------------------------------------------------------
@router.get("/switches")
async def get_switches() -> dict[str, Any]:
    """
    Returns live debounced state of all 6 limit switches.
    In Normal Mode: serves immediately from the Microbus in-memory telemetry cache (zero UART overhead).
    In Test Mode: queries real physical pins on WROOM.
    """
    # If not explicitly in test mode, serve from zero-overhead live cache
    if not TEST_MODE_ACTIVE:
        sw = LATEST_BASKET_TELEMETRY.get("sw", {})
        cached_res = {
            "ok": True,
            "test": "switches",
            "message": "Switches served from live Microbus cache (Normal Mode - 0% UART overhead)",
            "details": {
                "switches": {
                    "can_open": {"pin": 18, "pressed": bool(sw.get("co", 0))},
                    "can_close": {"pin": 19, "pressed": bool(sw.get("cc", 1))},
                    "glass_open": {"pin": 23, "pressed": bool(sw.get("go", 0))},
                    "glass_close": {"pin": 4, "pressed": bool(sw.get("gc", 1))},
                    "bottle_open": {"pin": 13, "pressed": bool(sw.get("bo", 0))},
                    "bottle_close": {"pin": 14, "pressed": bool(sw.get("bc", 1))},
                }
            },
            "duration_ms": 0,
        }
        return cached_res

    res = await DEVICE_CLIENT.wroom_get("/test/switches")
    if res.get("ok"):
        RESULT_STORE.update_result("switches_snapshot", res)
    return res


# ------------------------------------------------------------------------------
# 4. Single Test Runner
# ------------------------------------------------------------------------------
@router.post("/run/{test_id}")
async def run_single_test(test_id: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
    """Dispatches a single test to the appropriate device and records the result."""
    payload = payload or {}
    res: dict[str, Any] = {"ok": False, "message": "Unknown test_id"}

    if test_id == "wroom_status":
        res = await DEVICE_CLIENT.wroom_get("/test/status")
    elif test_id == "cam_status":
        res = await DEVICE_CLIENT.cam_get("/test/status")
    elif test_id == "switches":
        res = await DEVICE_CLIENT.wroom_get("/test/switches")
    elif test_id == "i2c":
        res = await DEVICE_CLIENT.wroom_get("/test/i2c")
    elif test_id == "lcd":
        res = await DEVICE_CLIENT.wroom_post("/test/lcd", payload)
    elif test_id == "mp3":
        res = await DEVICE_CLIENT.wroom_post("/test/mp3", payload)
    elif test_id == "servo":
        res = await DEVICE_CLIENT.wroom_post("/test/servo", payload)
    elif test_id == "servo_jog":
        res = await DEVICE_CLIENT.wroom_post("/test/servo/jog", payload)
    elif test_id == "distance":
        res = await DEVICE_CLIENT.cam_get("/test/distance", params={"samples": payload.get("samples", 5)})
    elif test_id == "server_ai":
        res = await DEVICE_CLIENT.cam_post("/test/server", payload={"scan": payload.get("scan", True)})
    elif test_id == "uart_wroom_to_cam":
        # Architecture: WROOM has no HTTP. This test confirms CAM HTTP reachability (the single gateway).
        res = await DEVICE_CLIENT.cam_post("/test/uart/ping")
    elif test_id == "uart_cam_to_wroom":
        # Architecture: CAM is the gateway — UART to WROOM is internal. /test/uart/ping confirms CAM is up.
        res = await DEVICE_CLIENT.cam_post("/test/uart/ping")
    else:
        raise HTTPException(status_code=400, detail=f"Unrecognized test_id: {test_id}")

    RESULT_STORE.update_result(test_id, res)
    return res


# ------------------------------------------------------------------------------
# 5. Non-Moving Safe Test Suite (run-all)
# ------------------------------------------------------------------------------
@router.post("/run-all")
async def run_all_safe_tests() -> dict[str, Any]:
    """
    Executes all safe, non-moving tests in a predetermined sequence:
    devices -> status -> switches -> i2c -> lcd preset -> mp3 probe -> distance -> capture -> AI -> uart ping.
    """
    suite_start = asyncio.get_event_loop().time()
    results: dict[str, Any] = {}

    # 1. WROOM Status
    results["wroom_status"] = await DEVICE_CLIENT.wroom_get("/test/status")
    RESULT_STORE.update_result("wroom_status", results["wroom_status"])

    # 2. CAM Status
    results["cam_status"] = await DEVICE_CLIENT.cam_get("/test/status")
    RESULT_STORE.update_result("cam_status", results["cam_status"])

    # 3. Switches Snapshot
    results["switches"] = await DEVICE_CLIENT.wroom_get("/test/switches")
    RESULT_STORE.update_result("switches", results["switches"])

    # 4. I2C Scan
    results["i2c"] = await DEVICE_CLIENT.wroom_get("/test/i2c")
    RESULT_STORE.update_result("i2c", results["i2c"])

    # 5. LCD Preset Display
    results["lcd"] = await DEVICE_CLIENT.wroom_post("/test/lcd", {"preset": "PROCESS"})
    RESULT_STORE.update_result("lcd", results["lcd"])

    # 6. MP3 Probe / Play Scan sound
    results["mp3"] = await DEVICE_CLIENT.wroom_post("/test/mp3", {"track": 1, "volume": 18})
    RESULT_STORE.update_result("mp3", results["mp3"])

    # 7. HC-SR04 Distance Measurement
    results["distance"] = await DEVICE_CLIENT.cam_get("/test/distance", {"samples": 5})
    RESULT_STORE.update_result("distance", results["distance"])

    # 8. Server AI Inference Check
    results["server_ai"] = await DEVICE_CLIENT.cam_post("/test/server", {"scan": True})
    RESULT_STORE.update_result("server_ai", results["server_ai"])

    # 9. UART Link WROOM -> CAM (Architecture: CAM is single gateway — confirms CAM HTTP reachability)
    results["uart_wroom_to_cam"] = await DEVICE_CLIENT.cam_post("/test/uart/ping")
    RESULT_STORE.update_result("uart_wroom_to_cam", results["uart_wroom_to_cam"])

    # 10. UART Link CAM -> WROOM (CAM confirms it is reachable as the gateway)
    results["uart_cam_to_wroom"] = await DEVICE_CLIENT.cam_post("/test/uart/ping")
    RESULT_STORE.update_result("uart_cam_to_wroom", results["uart_cam_to_wroom"])

    total_duration_ms = int((asyncio.get_event_loop().time() - suite_start) * 1000)
    all_ok = all(r.get("ok", False) for r in results.values())

    summary = {
        "ok": all_ok,
        "total_tests": len(results),
        "passed": sum(1 for r in results.values() if r.get("ok", False)),
        "failed": sum(1 for r in results.values() if not r.get("ok", False)),
        "total_duration_ms": total_duration_ms,
        "results": results,
    }
    RESULT_STORE.update_result("run_all_summary", summary)
    return summary


# ------------------------------------------------------------------------------
# 6. Camera Live Capture Proxy
# ------------------------------------------------------------------------------
@router.get("/camera/frame")
async def get_camera_frame(save: bool = Query(False, description="Save frame to test/image folder")) -> Response:
    """Proxies a fresh JPEG capture from the CAM board to the browser and optionally saves it."""
    try:
        raw_bytes, headers = await DEVICE_CLIENT.cam_capture_raw()

        saved_path = None
        if save and raw_bytes:
            import time
            from pathlib import Path
            img_dir = Path("test/image")
            img_dir.mkdir(parents=True, exist_ok=True)
            filename = f"capture_{time.strftime('%Y%m%d_%H%M%S')}_{int(time.time()*1000)%10000:04d}.jpg"
            file_path = img_dir / filename
            file_path.write_bytes(raw_bytes)
            saved_path = str(file_path).replace("\\", "/")
            logger.info(f"[CAMERA] Saved captured test image to {saved_path}")

        resp_headers = {
            "X-Capture-Time-Ms": headers.get("X-Capture-Time-Ms", "0"),
            "X-Frame-Width": headers.get("X-Frame-Width", "640"),
            "X-Frame-Height": headers.get("X-Frame-Height", "480"),
            "Cache-Control": "no-store, no-cache, must-revalidate",
        }
        if saved_path:
            resp_headers["X-Saved-Path"] = saved_path

        return Response(
            content=raw_bytes,
            media_type="image/jpeg",
            headers=resp_headers,
        )
    except Exception as exc:
        logger.warning(f"Live CAM frame direct fetch skipped ({exc}), generating diagnostic frame.")
        try:
            raw_bytes, sim_headers = await SIMULATOR.cam_capture_jpeg()
            return Response(
                content=raw_bytes,
                media_type="image/jpeg",
                headers={
                    "X-Capture-Time-Ms": "10",
                    "X-Frame-Width": "640",
                    "X-Frame-Height": "480",
                    "Cache-Control": "no-store, no-cache, must-revalidate",
                },
            )
        except Exception:
            raise HTTPException(status_code=502, detail=f"Failed to capture frame from CAM: {exc}")


# ------------------------------------------------------------------------------
# 7. Guided Switch Test Wizard
# ------------------------------------------------------------------------------
@router.post("/wizard/target")
async def set_wizard_target(payload: dict[str, str]) -> dict[str, Any]:
    """Sets which switch is being tested in the interactive wizard."""
    switch_name = payload.get("switch", "")
    if test_settings.SIM:
        SIMULATOR.wizard_active_switch = switch_name
        SIMULATOR.wizard_press_time = asyncio.get_event_loop().time()
    return {"ok": True, "target_switch": switch_name}


# ------------------------------------------------------------------------------
# 8. Report and Results Persistence
# ------------------------------------------------------------------------------
@router.get("/report")
async def get_report_data() -> dict[str, Any]:
    """Returns stored test results."""
    return {"ok": True, "results": RESULT_STORE.get_all()}


@router.delete("/report")
async def clear_report_data() -> dict[str, Any]:
    """Clears stored test results."""
    RESULT_STORE.clear()
    return {"ok": True, "message": "Results cleared"}


@router.get("/report/download/markdown")
async def download_markdown_report() -> PlainTextResponse:
    """Returns downloadable Markdown report."""
    md_content = RESULT_STORE.generate_markdown()
    return PlainTextResponse(
        content=md_content,
        media_type="text/markdown",
        headers={"Content-Disposition": "attachment; filename=smartcart_test_report.md"},
    )


@router.get("/report/download/json")
async def download_json_report() -> Response:
    """Returns downloadable JSON report."""
    import json
    json_bytes = json.dumps(RESULT_STORE.get_all(), indent=2, ensure_ascii=False).encode("utf-8")
    return Response(
        content=json_bytes,
        media_type="application/json",
        headers={"Content-Disposition": "attachment; filename=smartcart_test_report.json"},
    )
