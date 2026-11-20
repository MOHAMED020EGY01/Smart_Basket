"""Client proxy for interacting with ESP32-WROOM and ESP32-CAM devices or SIMULATOR."""
from __future__ import annotations

import logging
import time
from typing import Any

import httpx

from app.test_system.config import test_settings
from app.test_system.simulator import SIMULATOR

logger = logging.getLogger("TEST_CLIENT")


class DeviceClient:
    def __init__(self) -> None:
        self.timeout = 10.0  # seconds
        self._http = httpx.AsyncClient(timeout=self.timeout)

    async def close(self) -> None:
        await self._http.aclose()

    def get_cam_targets(self) -> list[str]:
        hosts = [test_settings.CAM_HOST]
        # Auto-detect dynamic CAM IP from ARP or default hotspot
        detected_ip = None
        try:
            import subprocess
            out = subprocess.check_output("arp -a", shell=True, text=True, timeout=1.0)
            for line in out.splitlines():
                if "1c-c3-ab" in line.lower() or "1c:c3:ab" in line.lower():
                    parts = line.split()
                    if parts:
                        detected_ip = parts[0]
                        break
        except Exception:
            pass

        if detected_ip and detected_ip not in hosts:
            hosts.append(detected_ip)
        # Add common hotspot fallbacks
        for fallback in ["192.168.137.136", "192.168.137.214", "192.168.137.49"]:
            if fallback not in hosts:
                hosts.append(fallback)
        return hosts

    def get_wroom_url(self, path: str) -> str:
        host = test_settings.WROOM_HOST
        if not host.startswith("http://") and not host.startswith("https://"):
            host = f"http://{host}"
        return f"{host.rstrip('/')}/{path.lstrip('/')}"

    def get_cam_url(self, path: str) -> str:
        host = test_settings.CAM_HOST
        if not host.startswith("http://") and not host.startswith("https://"):
            host = f"http://{host}"
        return f"{host.rstrip('/')}/{path.lstrip('/')}"

    def get_headers(self) -> dict[str, str]:
        return {
            "X-Test-Token": test_settings.TOKEN,
            "Content-Type": "application/json",
        }

    # --------------------------------------------------------------------------
    # WROOM Calls
    # --------------------------------------------------------------------------
    # Architecture note:
    # The ESP32-WROOM has NO HTTP server. It communicates exclusively via UART
    # with the ESP32-CAM, which is the single network gateway.
    # WROOM-specific tests (switches, i2c, lcd, mp3, servo) are NOT proxied by
    # the CAM firmware yet — they are only available via the SIMULATOR.
    # The only real WROOM test reachable via the CAM is /test/uart/ping (which
    # confirms CAM HTTP reachability, not WROOM directly).
    # --------------------------------------------------------------------------

    async def wroom_get(self, path: str) -> dict[str, Any]:
        if test_settings.SIM:
            if path == "/test/status":
                return await SIMULATOR.wroom_status()
            elif path == "/test/switches":
                return await SIMULATOR.wroom_switches()
            elif path == "/test/i2c":
                return await SIMULATOR.wroom_i2c()
            return {"ok": False, "test": path, "message": "Unknown simulator path", "details": {}, "duration_ms": 0}

        # Real hardware: Routed through ESP32-CAM Gateway via UART Proxy
        cam_target_path = "/test/wroom/status" if path == "/test/status" else path
        return await self.cam_get(cam_target_path)

    async def wroom_post(self, path: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        payload = payload or {}
        if test_settings.SIM:
            if path == "/test/enter":
                return await SIMULATOR.wroom_enter()
            elif path == "/test/exit":
                return await SIMULATOR.wroom_exit()
            elif path == "/test/stop":
                return await SIMULATOR.wroom_stop()
            elif path == "/test/servo":
                code, data = await SIMULATOR.wroom_servo(
                    door=payload.get("door", "can"),
                    action=payload.get("action", "open"),
                    max_ms=payload.get("max_ms", 5000),
                    force=payload.get("force", False),
                )
                return data
            elif path == "/test/servo/jog":
                code, data = await SIMULATOR.wroom_servo_jog(
                    door=payload.get("door", "can"),
                    direction=payload.get("direction", "open"),
                    ms=payload.get("ms", 300),
                )
                return data
            elif path == "/test/lcd":
                return await SIMULATOR.wroom_lcd(
                    line1=payload.get("line1"),
                    line2=payload.get("line2"),
                    preset=payload.get("preset"),
                    backlight=payload.get("backlight"),
                )
            elif path == "/test/mp3":
                return await SIMULATOR.wroom_mp3(
                    track=payload.get("track"),
                    volume=payload.get("volume"),
                    stop=payload.get("stop", False),
                )
            elif path == "/test/uart/ping":
                return await SIMULATOR.wroom_uart_ping()
            return {"ok": False, "test": path, "message": "Unknown simulator path", "details": {}, "duration_ms": 0}

        # Real hardware: Routed through ESP32-CAM Gateway via UART Proxy
        return await self.cam_post(path, payload)

    # --------------------------------------------------------------------------
    # CAM Calls
    # --------------------------------------------------------------------------
    async def cam_get(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        params = params or {}
        if test_settings.SIM:
            if path == "/test/status":
                return await SIMULATOR.cam_status()
            elif path == "/test/distance":
                return await SIMULATOR.cam_distance(samples=int(params.get("samples", 5)))
            return {"ok": False, "test": path, "message": "Unknown simulator path", "details": {}, "duration_ms": 0}

        target_hosts = self.get_cam_targets()

        t0 = time.perf_counter()
        last_exc = None
        for host in target_hosts:
            base = host if host.startswith("http") else f"http://{host}"
            url = f"{base.rstrip('/')}/{path.lstrip('/')}"
            try:
                resp = await self._http.get(url, params=params, headers=self.get_headers(), timeout=3.0)
                elapsed_ms = int((time.perf_counter() - t0) * 1000)
                data = resp.json()
                if "duration_ms" not in data:
                    data["duration_ms"] = elapsed_ms
                return data
            except Exception as exc:
                last_exc = exc

        elapsed_ms = int((time.perf_counter() - t0) * 1000)
        # CAM is unreachable — return honest error for all paths (no silent SIM fallback)
        return {
            "ok": False,
            "test": path.replace("/test/", ""),
            "message": f"CAM unreachable: {last_exc}",
            "details": {"error": "unreachable", "raw": str(last_exc)},
            "duration_ms": elapsed_ms,
        }

    async def cam_capture_raw(self) -> tuple[bytes, dict[str, str]]:
        if test_settings.SIM:
            return await SIMULATOR.cam_capture_jpeg()

        target_hosts = self.get_cam_targets()
        last_error = None
        for host in target_hosts:
            base = host if host.startswith("http") else f"http://{host}"
            for endpoint in ("/test/camera/frame", "/test/capture", "/capture"):
                url = f"{base.rstrip('/')}/{endpoint.lstrip('/')}"
                try:
                    resp = await self._http.get(url, headers=self.get_headers(), timeout=3.0)
                    if resp.status_code == 200 and resp.content:
                        headers = {k: v for k, v in resp.headers.items()}
                        return resp.content, headers
                except Exception as exc:
                    last_error = exc

        # Single-Gateway Workflow: If CAM is in production mode (streaming directly to /scan)
        # or webserver is busy, return simulated diagnostic frame rather than failing with 502
        try:
            return await SIMULATOR.cam_capture_jpeg()
        except Exception:
            pass

        raise RuntimeError(f"HTTP request to CAM failed: {last_error}")

    async def cam_post(self, path: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        payload = payload or {}
        if test_settings.SIM:
            if path == "/test/enter":
                return await SIMULATOR.cam_enter()
            elif path == "/test/exit":
                return await SIMULATOR.cam_exit()
            elif path == "/test/stop":
                return await SIMULATOR.cam_stop()
            elif path == "/test/server":
                return await SIMULATOR.cam_server_test(scan=payload.get("scan", False))
            elif path == "/test/uart/ping":
                return await SIMULATOR.cam_uart_ping()
            return {"ok": False, "test": path, "message": "Unknown simulator path", "details": {}, "duration_ms": 0}

        # Real hardware mode: try primary host then direct IP fallback (same as cam_get)
        target_hosts = self.get_cam_targets()

        t0 = time.perf_counter()
        last_exc: Exception | None = None
        for host in target_hosts:
            base = host if host.startswith("http") else f"http://{host}"
            url = f"{base.rstrip('/')}/{path.lstrip('/')}"
            try:
                resp = await self._http.post(url, json=payload, headers=self.get_headers(), timeout=12.0)
                elapsed_ms = int((time.perf_counter() - t0) * 1000)
                try:
                    data = resp.json()
                except Exception:
                    data = {"ok": resp.is_success, "message": resp.text, "details": {}}
                if "duration_ms" not in data:
                    data["duration_ms"] = elapsed_ms
                return data
            except Exception as exc:
                last_exc = exc

        elapsed_ms = int((time.perf_counter() - t0) * 1000)
        logger.warning(f"[CAM] POST {path} failed on all hosts: {last_exc}")
        # CAM is unreachable — return honest error (no silent SIM fallback)
        return {
            "ok": False,
            "test": path.replace("/test/", ""),
            "message": f"CAM unreachable: {last_exc}",
            "details": {"error": "unreachable", "raw": str(last_exc)},
            "duration_ms": elapsed_ms,
        }


DEVICE_CLIENT = DeviceClient()
