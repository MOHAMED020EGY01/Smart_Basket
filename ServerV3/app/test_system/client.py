"""Client proxy for interacting with ESP32-WROOM and ESP32-CAM hardware devices."""
from __future__ import annotations

import logging
import time
from typing import Any

import httpx

from app.test_system.config import test_settings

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
    # WROOM Calls (Routed through ESP32-CAM Gateway via UART Proxy)
    # --------------------------------------------------------------------------
    async def wroom_get(self, path: str) -> dict[str, Any]:
        cam_target_path = "/test/wroom/status" if path == "/test/status" else path
        return await self.cam_get(cam_target_path)

    async def wroom_post(self, path: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        return await self.cam_post(path, payload or {})

    # --------------------------------------------------------------------------
    # CAM Calls
    # --------------------------------------------------------------------------
    async def cam_get(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        params = params or {}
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
        return {
            "ok": False,
            "test": path.replace("/test/", ""),
            "message": f"CAM unreachable: {last_exc}",
            "details": {"error": "unreachable", "raw": str(last_exc)},
            "duration_ms": elapsed_ms,
        }

    async def cam_capture_raw(self) -> tuple[bytes, dict[str, str]]:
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

        raise RuntimeError(f"HTTP request to CAM failed: {last_error}")

    async def cam_post(self, path: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        payload = payload or {}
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
        return {
            "ok": False,
            "test": path.replace("/test/", ""),
            "message": f"CAM unreachable: {last_exc}",
            "details": {"error": "unreachable", "raw": str(last_exc)},
            "duration_ms": elapsed_ms,
        }


DEVICE_CLIENT = DeviceClient()
