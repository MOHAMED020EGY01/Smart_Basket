"""Simulator for Smart Cart hardware devices (ESP32-WROOM and ESP32-CAM).

Provides realistic stateful emulation of both boards when TEST_SIM=1.
Includes realistic latencies, simulated switch toggle sequences, servo movement
cycles with limit-switch completion, I2C scan, MP3 playback, and synthetic JPEG frames.
"""
from __future__ import annotations

import asyncio
import io
import time
from typing import Any

import cv2
import numpy as np


class DeviceSimulator:
    def __init__(self) -> None:
        # WROOM state
        self.wroom_mode: str = "normal"  # "normal" or "test"
        self.wroom_fsm: str = "READY"
        self.wroom_uptime_start: float = time.time()
        self.wroom_last_req: float = time.time()
        self.wroom_moving_door: str | None = None
        self.wroom_move_start: float = 0.0

        # CAM state
        self.cam_mode: str = "normal"
        self.cam_fsm: str = "IDLE"
        self.cam_uptime_start: float = time.time()
        self.cam_last_req: float = time.time()

        # Switches initial state: 1 = HIGH (released), 0 = LOW (pressed)
        # Default in cart: all doors closed (close switches pressed)
        self.switches = {
            "can_open": {"pin": 18, "raw_level": 1, "pressed": False},
            "can_close": {"pin": 19, "raw_level": 0, "pressed": True},
            "glass_open": {"pin": 23, "raw_level": 1, "pressed": False},
            "glass_close": {"pin": 4, "raw_level": 0, "pressed": True},
            "bottle_open": {"pin": 13, "raw_level": 1, "pressed": False},
            "bottle_close": {"pin": 14, "raw_level": 0, "pressed": True},
        }

        # Guided test wizard progression
        self.wizard_active_switch: str | None = None
        self.wizard_press_time: float = 0.0

        # LCD State
        self.lcd_line1: str = "Smart Cart"
        self.lcd_line2: str = "Ready"
        self.lcd_backlight: bool = True

        # MP3 State
        self.mp3_volume: int = 20
        self.mp3_playing_track: int | None = None

    # --------------------------------------------------------------------------
    # WROOM Handlers
    # --------------------------------------------------------------------------
    async def wroom_status(self) -> dict[str, Any]:
        await asyncio.sleep(0.01)
        uptime = int(time.time() - self.wroom_uptime_start)
        return {
            "ok": True,
            "test": "status",
            "message": "WROOM operational (SIMULATOR)",
            "details": {
                "device": "wroom",
                "mode": self.wroom_mode,
                "fsm_state": self.wroom_fsm,
                "uptime_s": uptime,
                "firmware_version": "2.1.0-sim",
                "heap_free_bytes": 184512,
                "wifi_rssi_dbm": -56,
                "wifi_ip": "192.168.1.105 (sim)",
                "switch_read_method": "direct_gpio",
                "last_error": "NONE",
            },
            "duration_ms": 10,
        }

    async def wroom_enter(self) -> dict[str, Any]:
        await asyncio.sleep(0.01)
        self.wroom_mode = "test"
        self.wroom_fsm = "TEST_IDLE"
        self.wroom_moving_door = None
        return {
            "ok": True,
            "test": "enter",
            "message": "Entered test mode successfully (SIM)",
            "details": {"mode": "test", "idle_timeout_ms": 300000},
            "duration_ms": 10,
        }

    async def wroom_exit(self) -> dict[str, Any]:
        await asyncio.sleep(0.01)
        self.wroom_mode = "normal"
        self.wroom_fsm = "READY"
        self.wroom_moving_door = None
        return {
            "ok": True,
            "test": "exit",
            "message": "Exited test mode, re-homing complete (SIM)",
            "details": {"mode": "normal"},
            "duration_ms": 10,
        }

    async def wroom_stop(self) -> dict[str, Any]:
        await asyncio.sleep(0.005)
        self.wroom_moving_door = None
        if self.wroom_mode == "test":
            self.wroom_fsm = "TEST_IDLE"
        return {
            "ok": True,
            "test": "stop",
            "message": "All actuators stopped immediately (SIM)",
            "details": {"servos_stopped": ["can", "glass", "bottle"]},
            "duration_ms": 5,
        }

    async def wroom_switches(self) -> dict[str, Any]:
        await asyncio.sleep(0.005)
        # Check wizard auto-simulation
        if self.wizard_active_switch and self.wizard_active_switch in self.switches:
            now = time.time()
            elapsed = now - self.wizard_press_time
            if 0.5 <= elapsed < 2.0:
                self.switches[self.wizard_active_switch]["pressed"] = True
                self.switches[self.wizard_active_switch]["raw_level"] = 0
            elif elapsed >= 2.0:
                self.switches[self.wizard_active_switch]["pressed"] = False
                self.switches[self.wizard_active_switch]["raw_level"] = 1

        return {
            "ok": True,
            "test": "switches",
            "message": "Switches read successfully (SIM)",
            "details": {
                "read_method": "direct_gpio",
                "active_level": "LOW",
                "switches": self.switches,
                "faults": {
                    "can_conflict": False,
                    "glass_conflict": False,
                    "bottle_conflict": False,
                },
            },
            "duration_ms": 5,
        }

    async def wroom_servo(self, door: str, action: str, max_ms: int = 5000, force: bool = False) -> tuple[int, dict[str, Any]]:
        if self.wroom_mode != "test":
            return 409, {
                "ok": False,
                "test": "servo",
                "message": "Refused: Device is not in test mode",
                "details": {"error": "not_in_test_mode"},
                "duration_ms": 2,
            }

        target_switch = f"{door}_{action}"
        if not force and self.switches.get(target_switch, {}).get("pressed", False):
            return 409, {
                "ok": False,
                "test": "servo",
                "message": f"Refused: Target limit switch '{target_switch}' is already pressed",
                "details": {"door": door, "action": action, "result": "refused", "hint": "Use force: true to override"},
                "duration_ms": 2,
            }

        # Simulate door travel (approx 1.2s)
        travel_time = min(1.2, max_ms / 1000.0)
        await asyncio.sleep(travel_time)

        # Update simulated switches
        opposite_action = "close" if action == "open" else "open"
        opposite_switch = f"{door}_{opposite_action}"

        if opposite_switch in self.switches:
            self.switches[opposite_switch]["pressed"] = False
            self.switches[opposite_switch]["raw_level"] = 1
        if target_switch in self.switches:
            self.switches[target_switch]["pressed"] = True
            self.switches[target_switch]["raw_level"] = 0

        return 200, {
            "ok": True,
            "test": "servo",
            "message": "Target limit switch reached (SIM)",
            "details": {
                "door": door,
                "action": action,
                "result": "reached_limit",
                "elapsed_ms": int(travel_time * 1000),
                "limit_switch": target_switch,
            },
            "duration_ms": int(travel_time * 1000),
        }

    async def wroom_servo_jog(self, door: str, direction: str, ms: int) -> tuple[int, dict[str, Any]]:
        if self.wroom_mode != "test":
            return 409, {
                "ok": False,
                "test": "servo_jog",
                "message": "Refused: Device is not in test mode",
                "details": {"error": "not_in_test_mode"},
                "duration_ms": 2,
            }

        clamped_ms = min(ms, 1000)
        await asyncio.sleep(clamped_ms / 1000.0)
        return 200, {
            "ok": True,
            "test": "servo_jog",
            "message": "Jog pulse completed (SIM)",
            "details": {"door": door, "direction": direction, "pulse_ms": clamped_ms},
            "duration_ms": clamped_ms,
        }

    async def wroom_i2c(self) -> dict[str, Any]:
        await asyncio.sleep(0.015)
        return {
            "ok": True,
            "test": "i2c",
            "message": "I2C scan complete (SIM)",
            "details": {
                "addresses_found_hex": ["0x27"],
                "expected_lcd_hex": "0x27",
                "lcd_detected": True,
            },
            "duration_ms": 15,
        }

    async def wroom_lcd(self, line1: str | None = None, line2: str | None = None, preset: str | None = None, backlight: bool | None = None) -> dict[str, Any]:
        await asyncio.sleep(0.01)
        if preset:
            presets = {
                "SCAN": ("SCAN...", ""),
                "PROCESS": ("PROCESS...", ""),
                "ACCEPTED": ("ACCEPTED", "Recycle OK"),
                "REJECT": ("REJECT", "Item Rejected"),
                "ERROR": ("ERROR", "SYS_ERR"),
            }
            p1, p2 = presets.get(preset.upper(), ("PRESET", preset))
            self.lcd_line1, self.lcd_line2 = p1, p2
        else:
            if line1 is not None:
                self.lcd_line1 = line1[:16]
            if line2 is not None:
                self.lcd_line2 = line2[:16]

        if backlight is not None:
            self.lcd_backlight = backlight

        return {
            "ok": True,
            "test": "lcd",
            "message": "LCD updated successfully (SIM)",
            "details": {
                "line1": self.lcd_line1,
                "line2": self.lcd_line2,
                "backlight": self.lcd_backlight,
            },
            "duration_ms": 10,
        }

    async def wroom_mp3(self, track: int | None = None, volume: int | None = None, stop: bool = False) -> dict[str, Any]:
        await asyncio.sleep(0.01)
        track_names = {1: "SCAN", 2: "ACCEPTED", 3: "THANKS", 4: "REJECT", 5: "ERROR"}
        action = "status"

        if stop:
            action = "stop"
            self.mp3_playing_track = None
        elif volume is not None:
            action = "volume"
            self.mp3_volume = min(volume, 25)
        elif track is not None:
            action = "play_track"
            self.mp3_playing_track = track

        return {
            "ok": True,
            "test": "mp3",
            "message": "MP3 command executed (SIM)",
            "details": {
                "player_online": True,
                "action": action,
                "track": self.mp3_playing_track,
                "track_name": track_names.get(self.mp3_playing_track or 0, "NONE"),
                "current_volume": self.mp3_volume,
                "max_safe_volume": 25,
            },
            "duration_ms": 10,
        }

    async def wroom_uart_ping(self) -> dict[str, Any]:
        await asyncio.sleep(0.008)
        return {
            "ok": True,
            "test": "uart_ping",
            "message": "UART roundtrip verified (WROOM -> CAM -> WROOM) [SIM]",
            "details": {
                "direction": "wroom_to_cam",
                "roundtrip_ms": 6,
                "received": "PONG",
            },
            "duration_ms": 8,
        }

    # --------------------------------------------------------------------------
    # CAM Handlers
    # --------------------------------------------------------------------------
    async def cam_status(self) -> dict[str, Any]:
        await asyncio.sleep(0.01)
        uptime = int(time.time() - self.cam_uptime_start)
        return {
            "ok": True,
            "test": "status",
            "message": "CAM operational (SIMULATOR)",
            "details": {
                "device": "cam",
                "mode": self.cam_mode,
                "fsm_state": self.cam_fsm,
                "uptime_s": uptime,
                "firmware_version": "2.1.0-sim",
                "heap_free_bytes": 115200,
                "psram_free_bytes": 4194304,
                "wifi_rssi_dbm": -52,
                "wifi_ip": "192.168.1.106 (sim)",
                "last_server_reachability": True,
                "last_error": "NONE",
            },
            "duration_ms": 10,
        }

    async def cam_enter(self) -> dict[str, Any]:
        await asyncio.sleep(0.01)
        self.cam_mode = "test"
        self.cam_fsm = "TEST"
        return {
            "ok": True,
            "test": "enter",
            "message": "CAM entered test mode (SIM)",
            "details": {"mode": "test", "idle_timeout_ms": 300000},
            "duration_ms": 10,
        }

    async def cam_exit(self) -> dict[str, Any]:
        await asyncio.sleep(0.01)
        self.cam_mode = "normal"
        self.cam_fsm = "IDLE"
        return {
            "ok": True,
            "test": "exit",
            "message": "CAM exited test mode (SIM)",
            "details": {"mode": "normal"},
            "duration_ms": 10,
        }

    async def cam_stop(self) -> dict[str, Any]:
        await asyncio.sleep(0.005)
        return {
            "ok": True,
            "test": "stop",
            "message": "CAM stopped all operations (SIM)",
            "details": {},
            "duration_ms": 5,
        }

    async def cam_distance(self, samples: int = 5) -> dict[str, Any]:
        await asyncio.sleep(0.05 * samples)
        # Synthetic reading around 24.5 cm
        base_d = 24.5
        return {
            "ok": True,
            "test": "distance",
            "message": "Distance measured successfully (SIM)",
            "details": {
                "samples_requested": samples,
                "valid_samples": samples,
                "timeouts": 0,
                "min_cm": base_d - 0.3,
                "avg_cm": base_d,
                "max_cm": base_d + 0.4,
                "threshold_cm": 50.0,
                "trigger_state": "in_range",
            },
            "duration_ms": int(50 * samples),
        }

    async def cam_capture_jpeg(self) -> tuple[bytes, dict[str, str]]:
        await asyncio.sleep(0.12)
        # Draw a synthetic 640x480 test card
        img = np.zeros((480, 640, 3), dtype=np.uint8)
        # Gradient background
        for y in range(480):
            img[y, :, :] = (int(y / 480 * 60) + 20, 40, int((480 - y) / 480 * 70) + 30)

        # Draw a test object (simulated aluminium can)
        cv2.rectangle(img, (240, 140), (400, 360), (192, 192, 192), -1)
        cv2.rectangle(img, (240, 140), (400, 360), (255, 255, 255), 2)
        cv2.ellipse(img, (320, 140), (80, 20), 0, 0, 360, (220, 220, 220), -1)
        cv2.putText(img, "SIM CAN", (270, 250), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (30, 30, 30), 2)

        # Overlay timestamp and test banner
        timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
        cv2.putText(img, f"SMART CART SIMULATOR | {timestamp}", (20, 35), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)

        success, encoded = cv2.imencode(".jpg", img, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
        raw_bytes = encoded.tobytes() if success else b""

        headers = {
            "Content-Type": "image/jpeg",
            "X-Capture-Time-Ms": "120",
            "X-Frame-Width": "640",
            "X-Frame-Height": "480",
            "X-Frame-Size-Bytes": str(len(raw_bytes)),
        }
        return raw_bytes, headers

    async def cam_server_test(self, scan: bool = False) -> dict[str, Any]:
        await asyncio.sleep(0.15)
        if not scan:
            return {
                "ok": True,
                "test": "server_health",
                "message": "AI server health check verified (SIM)",
                "details": {
                    "server_url": "http://127.0.0.1:8000/health",
                    "latency_ms": 14,
                    "status": "ok",
                },
                "duration_ms": 15,
            }

        # Simulated scan decision
        return {
            "ok": True,
            "test": "server_ai",
            "message": "AI inference roundtrip successful (SIM)",
            "details": {
                "server_url": "http://127.0.0.1:8000/scan",
                "latency_ms": 128,
                "predicted_class": "can",
                "confidence": 0.94,
                "threshold": 0.70,
                "firmware_decision": "ACCEPTED_CAN",
            },
            "duration_ms": 180,
        }

    async def cam_uart_ping(self) -> dict[str, Any]:
        await asyncio.sleep(0.008)
        return {
            "ok": True,
            "test": "uart_ping",
            "message": "UART roundtrip verified (CAM -> WROOM -> CAM) [SIM]",
            "details": {
                "direction": "cam_to_wroom",
                "roundtrip_ms": 5,
                "received": "PONG",
            },
            "duration_ms": 8,
        }


# Global simulator instance
SIMULATOR = DeviceSimulator()
