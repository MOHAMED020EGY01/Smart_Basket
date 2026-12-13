# ♻️ Smart Cart AI Recycling System

[![License: Apache 2.0](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE)

> An end-to-end, AI-powered smart recycling bin that senses, sees, classifies, and physically sorts recyclables — autonomously.

**Python 3.12+** · **FastAPI** · **YOLO26 (Ultralytics)** · **PyTorch** · **React 19** · **TypeScript** · **PlatformIO (ESP32)**

![Programming languages and technology stack](assets/tech-stack.svg)

---

## Table of Contents

- [Overview](#overview)
- [System at a Glance](#system-at-a-glance)
- [Key Features](#key-features)
- [System Architecture](#system-architecture)
- [Hardware](#hardware)
- [How It Works — Workflows](#how-it-works--workflows)
  - [1. Normal Basket Mode](#1-normal-basket-mode-event-driven-forward-only)
  - [2. Test & Diagnostic Mode](#2-test--diagnostic-mode-isolated-sandbox)
- [UART Protocol](#uart-protocol)
- [Project Structure](#project-structure)
- [Tech Stack](#tech-stack)
- [Getting Started](#getting-started)
- [Unified CLI — `manage.ps1`](#unified-cli--manageps1)
- [API Reference](#api-reference-serverv3--port-8000)
- [Fleet Sync Protocol](#fleet-sync-protocol)
- [Configuration](#configuration-environment-variables)
- [Security Notes](#security-notes)
- [Design Principles](#design-principles)
- [Troubleshooting](#troubleshooting)
- [Contributing](#contributing)
- [License](#license)

---

## Overview

The **Smart Cart AI Recycling System** converts a conventional waste bin into an autonomous sorting machine. When a user approaches with a recyclable item, an ultrasonic sensor detects the presence, an onboard camera captures a frame, and a **YOLO26 instance-segmentation model** classifies it as `can`, `glass`, or `bottle`. The system then opens the dedicated servo-driven door, verifies the door travel with limit switches, and delivers LCD + MP3 feedback — with every cycle streamed to a live web dashboard.

The design is split across **four cooperating layers**: a physically air-gapped controller, a camera-equipped network gateway, an AI edge server, and a real-time operator dashboard.

---

## System at a Glance

| Aspect | Detail |
|--------|--------|
| **Classification classes** | `can`, `glass`, `bottle` (models may also emit `other` / reject) |
| **Detection range** | Stable presence within **50 cm** (HC-SR04) |
| **Inference backend** | YOLO26 segmentation on CUDA (CPU fallback supported) |
| **Inter-controller link** | UART @ **115200 baud**, `\n`-terminated text lines |
| **Fleet persistence** | SQLite (WAL mode) |
| **Edge server** | FastAPI + Uvicorn on port **8000** |
| **Operator surface** | React 19 dashboard (`/dashboard`) + diagnostics (`/test`) |
| **Microcontroller targets** | ESP32-WROOM-32U, ESP32-CAM (OV2640) |

---

## Key Features

- **AI-powered classification** — YOLO26 segmentation with a confidence gate that rejects low-certainty items.
- **Deterministic, event-driven firmware** — fully non-blocking state machines on both microcontrollers, with no `delay()` or `pulseIn()` in the main loop.
- **Single-gateway, air-gapped topology** — the ESP32-WROOM-32U has no Wi-Fi/BLE; all networking flows through the ESP32-CAM over one shared UART bus.
- **Microbus telemetry** — switch, distance, and state data ride forward on the natural sorting sequence, eliminating reverse-polling in normal operation.
- **Fleet management** — idempotent device sync (boot/sequence decision table), at-least-once command delivery, and computed fill-level and online status.
- **Hardware diagnostic sandbox** — an isolated test mode that exercises every sensor and actuator individually from the dashboard.
- **Responsive operator dashboard** — React 19 + TypeScript, served directly by FastAPI.

---

## System Architecture

![Smart Cart AI system architecture](assets/architecture.svg)

**Layer responsibilities**

| Layer | Hardware / Stack | Responsibility |
|-------|------------------|----------------|
| **Body** | ESP32-WROOM-32U | Drives 3 servos, 6 limit switches, 16x2 I²C LCD, DFPlayer Mini MP3, and the HC-SR04 ultrasonic sensor. Air-gapped by design. |
| **Eye & Gateway** | ESP32-CAM (OV2640) | Captures JPEG frames, hosts an HTTP server on port 80, and proxies diagnostic requests to the WROOM over UART. |
| **Brain** | FastAPI + YOLO26 | Segments and classifies frames on GPU, persists fleet data in SQLite, and serves the dashboard. |
| **UI** | React 19 + Vite | Real-time fleet monitoring and a hardware diagnostics workbench. |

---

## Hardware

### ESP32-WROOM-32U (`firmware_main/src/CONFIG/pins.h`)

| GPIO | Function |
|------|----------|
| `5` | HC-SR04 TRIG (output) |
| `15` | HC-SR04 ECHO (input via level divider, hardware interrupt) |
| `16 / 17` | UART2 RX / TX → ESP32-CAM (`GPIO 1` / `GPIO 3`) |
| `25 / 26 / 27` | Servo PWM — CAN / GLASS / BOTTLE (LEDC) |
| `18 / 19` | Limit switch — CAN Open / Close |
| `23 / 4`  | Limit switch — GLASS Open / Close |
| `13 / 14` | Limit switch — BOTTLE Open / Close |
| `21 / 22` | I²C SDA / SCL (PCF8574 LCD @ `0x27`) |
| `33 / 32` | MP3 RX / TX (HardwareSerial → DFPlayer Mini) |

### ESP32-CAM (`firmware_cam/src/CONFIG/system_config.h`)

| GPIO | Function |
|------|----------|
| `3` | U0RXD → WROOM TX |
| `1` | U0TXD → WROOM RX |
| OV2640 | Dedicated D0–D7, XCLK, PCLK, VSYNC, HREF, SIOD, SIOC bus |

> ⚠️ **Critical rule** — UART0 on the CAM is physically wired to the WROOM. **No debug `Serial.print` is permitted** in production firmware; any output would corrupt the shared bus.

---

## How It Works — Workflows

The system operates in exactly **one of two mutually exclusive modes**, guaranteeing bus stability and safety interlocks.

### 1. Normal Basket Mode (Event-Driven, Forward-Only)

In normal operation the CAM and dashboard **never poll** the WROOM. All telemetry is piggybacked forward onto the natural sorting sequence — the **Microbus pattern**.

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant WROOM as ESP32-WROOM (Body)
    participant CAM as ESP32-CAM (Gateway)
    participant SVR as ServerV3 (FastAPI + YOLO26)

    User->>WROOM: Approaches item (< 50 cm to HC-SR04)
    Note over WROOM: Non-blocking interrupt confirms stable presence
    WROOM->>WROOM: LCD "Scanning..." + play scan audio
    WROOM->>CAM: UART: CAPTURE (+ switches, distance, counts)
    CAM->>CAM: Capture OV2640 JPEG frame
    CAM->>WROOM: UART: PROCESS
    Note over WROOM: Hold "Scanning..." >= 700 ms, then "Processing..."
    CAM->>SVR: HTTP POST /scan (raw JPEG + telemetry header)
    Note over SVR: YOLO26-seg infers class (can / glass / bottle)
    SVR-->>CAM: HTTP 200 { class_id, confidence }
    CAM->>WROOM: UART: RESULT:CAN
    WROOM->>WROOM: Open CAN servo -> wait for open limit switch
    WROOM->>WROOM: Hold door open (DOOR_WAIT_OPEN_MS) -> close servo
    WROOM-->>WROOM: Close limit switch pressed -> stop servo
    WROOM->>WROOM: LCD "Thank You!" + play thanks audio
    WROOM->>CAM: UART: READY (cycle reset)
```

**WROOM state machine** (`workflow.h`)

```
HOMING → READY → CAPTURE → PROCESS → ACCEPTED → DOOR_OPENING
      → DOOR_WAIT_OPEN → DOOR_CLOSING → THANK_YOU → COOLDOWN → READY
```

plus `REJECT_DISPLAY`, `ERROR_DISPLAY`, and `TEST` branches.

**CAM state machine** (`workflow.h`): `BOOT → IDLE → UPLOAD → REPORT → WAIT_READY → IDLE`, triggered by the `CAPTURE` event from the WROOM.

### 2. Test & Diagnostic Mode (Isolated Sandbox)

Entered from the dashboard. Both microcontrollers pause their autonomous logic so the UART bus becomes a safe, point-to-point request/response channel.

```mermaid
sequenceDiagram
    autonumber
    actor Dev as Developer (Web UI)
    participant SVR as ServerV3
    participant CAM as ESP32-CAM
    participant WROOM as ESP32-WROOM

    Dev->>SVR: POST /api/test/mode/enter
    SVR->>CAM: POST /test/mode/enter
    CAM->>WROOM: UART: TEST:ENTER
    Note over WROOM: FSM -> State::TEST (HC trigger disabled)
    Dev->>SVR: POST /api/test/run/{test_id}
    SVR->>CAM: proxy request
    CAM->>WROOM: UART: TEST:DISTANCE / SWITCHES / LCD / MP3 / SERVO
    WROOM-->>CAM: RESP:{...json...}
    CAM-->>SVR: JSON result -> Dev
    Dev->>SVR: POST /api/test/mode/exit
    SVR->>CAM: POST /test/mode/exit
    CAM->>WROOM: UART: TEST:EXIT
    Note over WROOM: HOMING routine (close all doors), re-enable HC-SR04 -> READY
```

**Available diagnostic commands (CAM → WROOM):**

| Command | Purpose |
|---------|---------|
| `TEST:STATUS` | Overall controller status |
| `TEST:SWITCHES` | Snapshot of all 6 limit switches |
| `TEST:I2C` | I²C bus / LCD presence scan |
| `TEST:DISTANCE` | Multi-sample HC-SR04 reading |
| `TEST:LCD:<preset>` | Render a preset test string |
| `TEST:MP3:<track>:<vol>` | Trigger test audio |
| `TEST:SERVO:<door>:<action>` | Direct servo jog |
| `TEST:STOP` | Emergency all-actuator halt |
| `TEST:ENTER` / `TEST:EXIT` | Enter / leave test mode |

> 🛡️ Test mode also **auto-exits after 5 minutes** of HTTP inactivity, re-enabling the HC-SR04 trigger for safety.

---

## UART Protocol

Defined once in [`shared/uart_protocol.h`](file:///d:/Project/Multi%20project%20integration/SmartBasket/Final_Project_V2/shared/uart_protocol.h) and shared by both firmwares. Text lines, `\n`-terminated, **115200 baud**.

| Direction | Message | Meaning |
|-----------|---------|---------|
| WROOM → CAM | `CAPTURE` | Trigger a camera capture (payload carries telemetry) |
| WROOM → CAM | `BUSY` / `READY` | Cycle in progress / ready for next item |
| CAM → WROOM | `PROCESS` | Frame captured, upload to AI server in progress |
| CAM → WROOM | `RESULT:CAN` / `:GLASS` / `:BOTTLE` / `:REJECT` | Classification result |
| CAM → WROOM | `ERROR:<code>` | `WIFI`, `CAM_FAIL`, `SERVER_TIMEOUT`, `BAD_RESPONSE` |
| Both | `PING` / `PONG` | Liveness check |
| CAM → WROOM | `TEST:*` | Diagnostic commands (test mode only) |
| WROOM → CAM | `RESP:<json>` | Diagnostic response |

---

## Project Structure

```
Final_Project_V2/
├── firmware_main/            # ESP32-WROOM-32U firmware (actuators & sensors)
│   └── src/
│       ├── CONFIG/           # pins.h, timing_config.h, switch_map.h, secrets.example.h
│       ├── WORKFLOW/         # FSM + door sequencing
│       ├── SERVO/ SWITCHES/  # Actuator & limit-switch drivers
│       ├── LCD/ MP3/ HC-SR04/# Peripherals
│       └── UART/             # UART link + test handler
├── firmware_cam/             # ESP32-CAM firmware (camera + network gateway)
│   └── src/
│       ├── CONFIG/           # system_config.h, secrets.example.h
│       ├── CAMERA/ AI/       # OV2640 driver + AI HTTP client
│       ├── WIFI/ UART/       # Connectivity + WROOM link
│       └── TEST/             # HTTP test server
├── shared/
│   └── uart_protocol.h       # Single source of truth for the UART contract
├── ServerV3/                 # FastAPI + YOLO26 edge server
│   ├── main.py               # App entry point (port 8000)
│   ├── app/
│   │   ├── core/             # /scan, /health, model loader, config
│   │   ├── fleet/            # SQLite fleet registry, sync, auth
│   │   └── test_system/      # Hardware diagnostics API + simulator
│   ├── Ai/Model/best.pt      # YOLO26 segmentation weights (git-ignored)
│   └── web/                  # React 19 + TypeScript dashboard
├── Sound/                    # MP3/WAV audio feedback files
├── AGENTS/                   # In-depth engineering documentation
├── manage.ps1                # Unified CLI (build / flash / run)
└── README.md
```

---

## Tech Stack

| Domain | Technology |
|--------|------------|
| **Edge AI** | Ultralytics YOLO26 (segmentation), PyTorch, OpenCV, NumPy |
| **Backend** | FastAPI, Uvicorn, Pydantic v2, SQLite |
| **Frontend** | React 19, TypeScript 7, Vite |
| **Firmware** | ESP-IDF / Arduino framework via PlatformIO (C++) |
| **Tooling** | PowerShell automation (`manage.ps1`), PlatformIO CLI |

---

## Getting Started

### Prerequisites

| Tool | Version |
|------|---------|
| Python | 3.12+ |
| Node.js | 20+ |
| PlatformIO CLI | latest |
| *(Optional)* NVIDIA GPU | CUDA for accelerated inference |

### 1. Server (ServerV3)

```powershell
cd ServerV3
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Place your YOLO26 segmentation weights at `ServerV3/Ai/Model/best.pt`. If `best.pt` is absent, the server falls back to the bundled `yoloe-26x-seg.pt`.

### 2. Web Dashboard

```powershell
npm --prefix ServerV3/web install
npm --prefix ServerV3/web run build      # outputs ServerV3/web/dist (served by FastAPI)
```

### 3. Firmware Configuration

Copy the template to a real secrets file and fill in your values. This file is **git-ignored**.

```
firmware_cam/src/CONFIG/secrets.example.h   ->   secrets.h
firmware_main/src/CONFIG/secrets.example.h  ->   secrets.h
```

| Secret | Where | Purpose |
|--------|-------|---------|
| `WIFI_SSID` / `WIFI_PASSWORD` | CAM | 2.4 GHz Wi-Fi credentials |
| `SERVER_URL` | CAM | `http://<PC_LAN_IP>:8000` |
| `TEST_API_TOKEN` | WROOM / CAM | Must match the server's `TEST_TOKEN` |
| `DEVICE_KEY` | WROOM | Must match the fleet's `DEVICE_KEY` |

### 4. Flash & Run

```powershell
.\manage.ps1 flash-main COM8     # Flash ESP32-WROOM-32U
.\manage.ps1 flash-cam  COM3     # Flash ESP32-CAM (tie GPIO0 -> GND first)
.\manage.ps1 run-prod            # Start server in production mode (real hardware)
```

---

## Unified CLI — `manage.ps1`

| Command | Description |
|---------|-------------|
| `flash-main [Port]` | Compile & flash the WROOM firmware |
| `flash-cam [Port]` | Compile & flash the CAM firmware |
| `build-web` | Build the React bundle (Vite) |
| `dev-web` | Start the Vite dev server (HMR) |
| `run-prod` | Run ServerV3 with the real model + real hardware |
| `run-test` | Run ServerV3 in diagnostic / simulator mode (no hardware) |
| `seed-demo` | Seed realistic demo fleet data into SQLite |
| `monitor [Port]` | Open the serial monitor (115200 baud) |
| `ports` | List available COM ports |
| `clean` | Remove PlatformIO and Web build artifacts |

---

## API Reference (ServerV3 · port 8000)

### Production Inference

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/health` | Health check |
| `POST` | `/scan` | Classify an uploaded image (raw `image/jpeg` body or multipart). Optionally ingests `X-Basket-Telemetry`. |

`POST /scan` response:

```json
{ "class_id": 0, "class": "can", "confidence": 0.95 }
```

| `class_id` | Class |
|:----------:|-------|
| `0` | `can` |
| `1` | `glass` |
| `2` | `bottle` |
| `-1` | `other` |

### Fleet Management (`/api/baskets/*`)

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/baskets/sync` | Device push sync (`X-Device-Key` required, 8 KB body limit, rate-limited) |
| `GET` | `/api/baskets` | List all baskets with fill %, online flag, and summary |
| `GET` | `/api/baskets/{id}` | Single basket detail |
| `GET` | `/api/baskets/{id}/history?range=24h\|7d\|30d` | Time-bucketed counts for charts |
| `GET` | `/api/baskets/{id}/events?limit=50` | Recent event audit log |
| `PATCH` | `/api/baskets/{id}` | Update name / location metadata |
| `POST` | `/api/baskets/{id}/commands/reset-counts` | Queue a reset-counts command |
| `POST` | `/api/baskets/{id}/empty` | Mark basket emptied (zero counts now) |
| `DELETE` | `/api/baskets/{id}` | Remove a basket and its events |

### Fleet Auth (`/api/fleet/auth/*`)

`GET /status` · `POST /login` · `POST /logout` — active when `DASH_PASSWORD` is set.

### Hardware Diagnostics (`/api/test/*`)

`GET /devices` · `POST /mode/{enter|exit}` · `POST /stop` · `GET /switches` · `POST /run/{test_id}` · `POST /run-all` · `GET /camera/frame` · `GET /report` · `DELETE /report` · Markdown/JSON report downloads.

---

## Fleet Sync Protocol

Devices push compressed snapshots via `POST /api/baskets/sync`. The server applies an **idempotent** decision table keyed on `(boot_id, seq)`:

| Condition | Outcome | Effect |
|-----------|---------|--------|
| New basket & auto-register on | `applied` | Register + insert counters |
| Same `boot_id`, equal `seq` | `duplicate` | Refresh heartbeat only |
| Same `boot_id`, `seq` < last | `stale` | Ignore data |
| Same `boot_id`, `seq` > last | `applied` | Compute counter deltas → events |
| Any counter decreased | `counter_reset` | Emit a `reset` event |
| Different `boot_id` | `reboot` | New boot event + delta reconciliation |

Commands are delivered **at-least-once** (pending → delivered → acked), with a TTL for expiration and idempotent ACK handling.

---

## Configuration (Environment Variables)

| Variable | Default | Scope |
|----------|---------|-------|
| `MOCK` | `0` | Core — skip model, return cycling mock predictions |
| `TEST_SIM` | `1` | Test system — offline simulator (no hardware) |
| `TEST_WROOM_HOST` / `TEST_CAM_HOST` | mDNS names | Test system — device targets |
| `TEST_TOKEN` | `smartcart-test-token-change-me` | Test API shared token |
| `DEVICE_KEY` | `smartcart-fleet-device-key` | Fleet device authentication |
| `DASH_PASSWORD` | *(empty → public)* | Fleet dashboard login |
| `FLEET_SECRET_KEY` | dev default | Session cookie signing |
| `AUTO_REGISTER` / `MAX_BASKETS` | `1` / `50` | Fleet registration & quota |
| `RATE_LIMIT_SYNC` | `30` | Sync requests / min (per IP & per basket) |
| `COMMAND_TTL_S` | `86400` | Command time-to-live |
| `FLEET_RETENTION_DAYS` | `90` | Event retention window |

---

## Security Notes

- **Device authentication** — `/api/baskets/sync` requires `X-Device-Key`, compared in constant time (`hmac.compare_digest`), with brute-force rate limiting.
- **Dashboard protection** — set `DASH_PASSWORD` to require an HMAC-signed session cookie (7-day validity, `httponly`, `samesite=lax`).
- **Rate limiting** — login (5/min), device auth failures (10/min), and sync (per IP + per basket).
- **Secrets hygiene** — `secrets.h`, `*.env`, model weights (`*.pt`), and databases are excluded via `.gitignore`.
- **Input validation** — strict Pydantic models (`extra="forbid"`), basket-id regex `^SC-[0-9A-F]{6}$`, and an 8 KB body cap.

---

## Design Principles

1. **Never mix UART protocols** — normal mode is forward-only; `TEST:*` traffic is reserved for test mode.
2. **No blocking in the main loop** — no `pulseIn()` or long `delay()`; the HC-SR04 uses a hardware interrupt on GPIO 15 with watchdog guards.
3. **CAM UART silence** — no debug prints on UART0 in CAM production code.
4. **Scan display minimum duration** — retain the LCD "Scanning..." message and audio for **≥ 700 ms** for user perception.
5. **Document preservation** — keep existing hardware mappings and comments intact.

---

## Troubleshooting

| Symptom | Likely Cause | Resolution |
|---------|--------------|------------|
| CAM never sees the WROOM | Mismatched UART pins / baud | Verify `GPIO 16/17` ↔ CAM `GPIO 1/3` and 115200 baud |
| `ERROR:SERVER_TIMEOUT` from CAM | Server unreachable | Check `SERVER_URL`, PC LAN IP, firewall, and that port 8000 is listening |
| Items rejected constantly | Low model confidence | Verify `best.pt` is loaded and the confidence threshold is appropriate |
| Dashboard empty after sync | Device key mismatch | Ensure firmware `DEVICE_KEY` matches the server's `DEVICE_KEY` |
| Servo never stops | Limit switch not triggering | Inspect the matching Open/Close switch wiring and COM port mapping |
| No network at all | CAM stuck in setup mode | Confirm 2.4 GHz Wi-Fi credentials; ESP32-CAM does not support 5 GHz |

---

## Contributing

1. Branch from `main`.
2. Keep firmware changes non-blocking and free of UART debug output.
3. Rebuild the web bundle (`manage.ps1 build-web`) when touching the dashboard.
4. Describe hardware-dependent changes and any pin remaps in your pull request.

---

## License

This project is licensed under the **Apache License 2.0**.

See the full license text in the [`LICENSE`](LICENSE) file.

**Copyright 2026 MOHAMED020EGY01**
