# ♻️ Smart Cart AI Recycling System

[![License: Apache 2.0](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE)

> An end-to-end, AI-powered smart recycling bin that senses, sees, classifies, and physically sorts recyclables — autonomously.

**Python 3.12+** · **FastAPI** · **YOLO26 (Ultralytics)** · **PyTorch (CUDA)** · **React 19** · **TypeScript** · **PlatformIO (ESP32)**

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
- [Server Decision Engine](#server-decision-engine)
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
- [Documentation](#documentation)
- [Troubleshooting](#troubleshooting)
- [Contributing](#contributing)
- [License](#license)

---

## Overview

The **Smart Cart AI Recycling System** converts a conventional waste bin into an autonomous sorting machine. When a user approaches with a recyclable item, an ultrasonic sensor detects the presence, an onboard camera captures a frame, and a **YOLO instance-segmentation model** classifies it. The server then decides — from the bin's per-basket configuration — **which door to open or whether to reject**, and the controller executes that decision, verifying the door travel with limit switches and delivering LCD + MP3 feedback. Every cycle is streamed to a live web dashboard.

The design is split across **four cooperating layers**: a physically air-gapped controller, a camera-equipped network gateway, an AI edge server, and a real-time operator dashboard.

---

## System at a Glance

| Aspect | Detail |
|--------|--------|
| **Classification** | Dynamic — driven by the active model's classes and each basket's door mapping (current model: `can`, `glass`, `bottle`, plus `other`) |
| **Decision maker** | Server (never the firmware) — applies per-basket rules, returns `action: open\|reject` + target `door` |
| **Doors** | 3 physical doors (Door 1/2/3); served by continuous-rotation servos + 6 limit switches |
| **Detection range** | Stable presence within **50 cm** (HC-SR04, hardware interrupt) |
| **Inference backend** | YOLO26 segmentation on CUDA (CPU + MOCK fallback supported) |
| **Inter-controller link** | UART @ **115200 baud**, 8N1, `\n`-terminated ASCII lines |
| **Basket identity** | `SC-<LAST6HEX>` derived from the CAM's MAC; provisioned via software AP |
| **Fleet persistence** | SQLite (WAL mode) |
| **Edge server** | FastAPI + Uvicorn on port **8000** |
| **Operator surface** | React 19 dashboard (`/dashboard`) + diagnostics workbench (`/test`) |
| **Microcontroller targets** | ESP32-WROOM-32U, ESP32-CAM (OV2640, AI-Thinker) |

---

## Key Features

- **Server-side decision engine** — the server classifies, applies the basket's allowed classes, door mapping, and confidence thresholds, then returns `open` vs `reject` and the target door. Firmware executes blindly.
- **Per-basket configuration** — every basket has its own door→class mapping, per-class confidence thresholds, and assigned YOLO model, editable live from the dashboard.
- **Deterministic, event-driven firmware** — fully non-blocking state machines on both microcontrollers, with no `delay()` or `pulseIn()` in the main loop.
- **Single-gateway, air-gapped topology** — the ESP32-WROOM-32U has no Wi-Fi/BLE; all networking flows through the ESP32-CAM over one shared UART bus.
- **Microbus telemetry** — switch, distance, and state data ride forward on the natural sorting sequence, eliminating reverse-polling in normal operation.
- **AI active-learning loop** — every scan is saved to `Original/`, annotated into `Analysis/`, and added to a YOLO training set under `boost/<CLASS>/`.
- **Fleet management** — idempotent device sync (boot/sequence decision table), pull-based remote command queue (locate / reset-counts), and computed fill-level and online status.
- **Software-AP provisioning** — the CAM brings up a `SmartBasket-Setup-*` portal when Wi-Fi drops, so Wi-Fi/server credentials are set from a phone without reflashing.
- **Hardware diagnostic sandbox** — an isolated test mode that exercises every sensor and actuator individually from the dashboard.
- **Responsive operator dashboard** — React 19 + TypeScript, served directly by FastAPI.

---

## System Architecture

![Smart Cart AI system architecture](assets/architecture.svg)

**Layer responsibilities**

| Layer | Hardware / Stack | Responsibility |
|-------|------------------|----------------|
| **Body** | ESP32-WROOM-32U | Drives 3 servos, 6 limit switches, 16x2 I²C LCD, DFPlayer Mini MP3, and the HC-SR04 ultrasonic sensor. Air-gapped by design. |
| **Eye & Gateway** | ESP32-CAM (OV2640) | Captures JPEG frames, runs the diagnostic HTTP server, proxies requests to the WROOM over UART, and hosts the provisioning portal. |
| **Brain** | FastAPI + YOLO26 | Segments and classifies frames on GPU, applies per-basket decision rules, persists fleet data in SQLite, and serves the dashboard. |
| **UI** | React 19 + Vite | Real-time fleet monitoring and a hardware diagnostics workbench. |

---

## Hardware

### ESP32-WROOM-32U (`firmware_main/src/CONFIG/pins.h`)

| GPIO | Function |
|------|----------|
| `5` | HC-SR04 TRIG (output) |
| `15` | HC-SR04 ECHO (input via level divider, hardware interrupt) |
| `16 / 17` | UART2 RX / TX → ESP32-CAM (`GPIO 1` / `GPIO 3`) |
| `26 / 25 / 27` | Servo PWM — Door 1 / Door 2 / Door 3 (LEDC) |
| `23 / 4`  | Limit switch — Door 1 Open / Close |
| `18 / 19` | Limit switch — Door 2 Open / Close |
| `13 / 14` | Limit switch — Door 3 Open / Close |
| `21 / 22` | I²C SDA / SCL (PCF8574 LCD @ `0x27`) |
| `33 / 32` | MP3 RX / TX (HardwareSerial → DFPlayer Mini) |

> Door 1 and Door 2 servo/switch pins were swapped per [ADR-008](file:///d:/Project/Multi%20project%20integration/SmartBasket/Final_Project_V3/DOC/decisions/008-door1-door2-pin-swap.md).

### ESP32-CAM (`firmware_cam/src/CONFIG/system_config.h`)

| GPIO | Function |
|------|----------|
| `3` | U0RXD ← WROOM TX (`GPIO 17`) |
| `1` | U0TXD → WROOM RX (`GPIO 16`) |
| `4` | Onboard Flash LED (used by the "locate basket" command) |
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
    WROOM->>CAM: UART: EVENT:CAPTURE (telemetry: switches, distance)
    CAM->>CAM: Capture OV2640 JPEG frame
    CAM->>WROOM: UART: PROCESS
    Note over WROOM: Hold "Scanning..." >= 700 ms, then "Processing..."
    CAM->>SVR: HTTP POST /scan (raw JPEG + X-Basket-ID + telemetry)
    Note over SVR: YOLO26 infers class -> apply bin config & thresholds
    SVR-->>CAM: HTTP 200 { action, door, class, confidence }
    alt action = open
        CAM->>WROOM: UART: RESULT:DOOR1
        WROOM->>WROOM: Open servo -> wait for open limit switch
        WROOM->>WROOM: Hold door open -> close servo
        WROOM->>WROOM: Close limit switch pressed -> stop servo
        WROOM->>WROOM: LCD "Thank You!" + play thanks audio
    else action = reject
        CAM->>WROOM: UART: RESULT:REJECT
        WROOM->>WROOM: LCD "Rejected" + reject audio (no servo motion)
    end
    WROOM->>CAM: UART: EVENT:READY (cycle reset)
```

**WROOM state machine** (`workflow.h`)

```
HOMING → READY → CAPTURE → PROCESS → ACCEPTED → DOOR_OPENING
      → DOOR_WAIT_OPEN → DOOR_CLOSING → THANK_YOU → COOLDOWN → READY
```

plus `REJECT_DISPLAY`, `ERROR_DISPLAY`, and `TEST` branches.

**CAM state machine** (`workflow.h`): the enum declares `BOOT → IDLE → DETECT → CAPTURE → UPLOAD → REPORT → WAIT_READY`, but the implemented loop only handles `BOOT → IDLE → UPLOAD → REPORT → WAIT_READY → IDLE` (`DETECT` and `CAPTURE` are declared but unused). Transitions are triggered by the `CAPTURE` event from the WROOM. The CAM also sends a fleet heartbeat every **15 s**.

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
| `TEST:SERVO:<door>:<action>` | Direct servo jog (`door1`/`door2`/`door3`) |
| `TEST:STOP` | Emergency all-actuator halt |
| `TEST:ENTER` / `TEST:EXIT` | Enter / leave test mode |

> 🛡️ While not in test mode, `GET /api/test/switches` is served from the zero-overhead Microbus cache instead of hitting the bus.

---

## Server Decision Engine

Every `POST /scan` runs the same pipeline:

1. **Identify the basket** from `X-Basket-ID` (or `?basket_id=`, else the default `SC-5368F0`).
2. **Load the bin configuration** — door→class map, per-class confidence thresholds, default threshold, and assigned model.
3. **Run inference** with the basket's assigned YOLO model.
4. **Decide**:
   - The class must be assigned to at least one door (`allowed_classes`) **and** meet its confidence threshold (class-specific, else default).
   - Among matching doors, pick the one with the lowest fill ratio (`count / capacity`); ties resolve to the lowest door number.
   - Otherwise → `action: "reject"`, `door: null`.
5. **Persist** — the serving door's counter increments, a `basket_events` row is written, and the basket is touched as online.

`door_mapping` is keyed by **physical door**; the same class may be assigned to multiple doors. Model classes are **not** limited to the three-door hardware count.

---

## UART Protocol

Defined once in [`shared/uart_protocol.h`](file:///d:/Project/Multi%20project%20integration/SmartBasket/Final_Project_V3/shared/uart_protocol.h) and shared by both firmwares. Text lines, `\n`-terminated, **115200 baud (8N1)**.

| Direction | Message | Meaning |
|-----------|---------|---------|
| WROOM → CAM | `EVENT:CAPTURE:{...}` | Trigger a camera capture (payload carries telemetry) |
| WROOM → CAM | `EVENT:BUSY:{...}` / `EVENT:READY:{...}` | Cycle in progress / ready for next item |
| CAM → WROOM | `PROCESS` | Frame captured, upload to AI server in progress |
| CAM → WROOM | `RESULT:DOOR1` / `:DOOR2` / `:DOOR3` | Open the given physical door |
| CAM → WROOM | `RESULT:REJECT` | Reject — no servo moves |
| CAM → WROOM | `ERROR:<code>` | `WIFI`, `CAM_FAIL`, `SERVER_TIMEOUT`, `BAD_RESPONSE` |
| Both | `PING` / `PONG` | Liveness check |
| CAM → WROOM | `TEST:*` | Diagnostic commands (test mode only) |
| WROOM → CAM | `RESP:<json>` | Diagnostic response |

> Telemetry payload keys (`sw` snapshot): `d1o`/`d1c`, `d2o`/`d2c`, `d3o`/`d3c` for each door's open/close switch (`1` = pressed).

The authoritative contract lives in [`DOC/architecture/PROTOCOL_CONTRACT.md`](file:///d:/Project/Multi%20project%20integration/SmartBasket/Final_Project_V3/DOC/architecture/PROTOCOL_CONTRACT.md) and must be updated in the same session as any interface change.

---

## Project Structure

```
Final_Project_V3/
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
│       ├── WIFI/ UART/       # STA + SoftAP portal, WROOM link
│       └── TEST/             # HTTP test server
├── shared/
│   └── uart_protocol.h       # Single source of truth for the UART contract
├── ServerV3/                 # FastAPI + YOLO26 edge server
│   ├── main.py               # App entry point (port 8000)
│   ├── app/
│   │   ├── core/             # /scan, /health, model loader, config
│   │   ├── fleet/            # SQLite fleet registry, sync, bins, auth
│   │   └── test_system/      # Hardware diagnostics API
│   ├── Ai/Model/best.pt      # YOLO26 weights (git-ignored; falls back to yoloe-26x-seg.pt)
│   ├── data/scans/           # Original/, Analysis/, boost/<CLASS>/ (git-ignored)
│   └── web/                  # React 19 + TypeScript dashboard
├── Sound/                    # MP3/WAV audio feedback files
├── DOC/                      # Authoritative engineering documentation (see DOC/0-INDEX.md)
├── AGENTS.md                 # Agent router: mandatory read-first + change rules
├── manage.ps1                # Unified CLI (build / flash / run)
└── README.md
```

---

## Tech Stack

| Domain | Technology |
|--------|------------|
| **Edge AI** | Ultralytics YOLO26 (segmentation), PyTorch (CUDA 12.1), OpenCV, NumPy |
| **Backend** | FastAPI, Uvicorn, Pydantic v2 / pydantic-settings, SQLite |
| **Frontend** | React 19, TypeScript 7, Vite 8, @phosphor-icons/react |
| **Firmware** | Arduino framework via PlatformIO (C++), FreeRTOS dual-core |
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
| `WIFI_SSID` / `WIFI_PASSWORD` | CAM (`secrets.h`) | 2.4 GHz Wi-Fi credentials (overridable at runtime via the SoftAP portal) |
| `SERVER_URL` | CAM (`secrets.h`) | `http://<PC_LAN_IP>:8000` |
| `TEST_API_TOKEN` | CAM | Checked by the CAM test server; must match the server's `TEST_TOKEN` (also reserved, but unused, in the WROOM template) |
| `DEVICE_KEY` | CAM | Sent with `POST /api/baskets/sync`; must match the fleet's `DEVICE_KEY` (currently hardcoded in `firmware_cam/src/AI/ai_client.cpp`) |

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
| `run-test` | Run ServerV3 in diagnostic hardware mode |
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
{ "class_id": 0, "class": "can", "confidence": 0.95, "action": "open", "door": "door1" }
```

On rejection (no item recognized): `{ "class_id": -1, "class": "other", "confidence": 0.0, "action": "reject", "door": null }`.

### Fleet Management (`/api/baskets/*`)

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/baskets/sync` | Device push sync (`X-Device-Key` required, 8 KB body limit, rate-limited) |
| `GET` | `/api/baskets` | List all baskets with fill %, online flag, and summary |
| `POST` | `/api/baskets` | Manually register a basket |
| `GET` | `/api/baskets/{id}` | Single basket detail |
| `GET` | `/api/baskets/{id}/history?range=1h\|24h\|7d\|30d` | Time-bucketed counts for charts |
| `GET` | `/api/baskets/{id}/events?limit=50` | Recent event audit log |
| `PATCH` | `/api/baskets/{id}` | Update name / location / rename basket |
| `DELETE` | `/api/baskets/{id}` | Remove a basket and its events |
| `POST` | `/api/baskets/{id}/commands/reset-counts` | Queue a reset-counts command |
| `POST` | `/api/baskets/{id}/empty?bin_type=door1\|door2\|door3` | Empty one compartment (omit `bin_type` for all) |
| `POST` | `/api/baskets/{id}/locate` | Blink the CAM flash LED to find the basket |

### Bin Configuration & Models

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` / `PUT` | `/api/bins/{id}/config` | Read / update the basket's `door_mapping`, `confidence_thresholds`, `default_threshold`, `model_name` |
| `GET` / `PUT` | `/api/baskets/{id}/config` | Alias of `/api/bins/{id}/config` |
| `GET` | `/api/models` | Discover available `.pt` models and their classes |

Example config:

```json
{
  "door_mapping": { "door1": "can", "door2": "glass", "door3": "bottle" },
  "confidence_thresholds": { "can": 0.75, "glass": 0.80 },
  "default_threshold": 0.75,
  "model_name": "best.pt"
}
```

### Fleet Auth (`/api/fleet/auth/*`)

`GET /status` · `POST /login` · `POST /logout` — active when `DASH_PASSWORD` is set.

### Hardware Diagnostics (`/api/test/*`)

`GET /devices` · `POST /config/hosts` · `POST /mode/{enter|exit}` · `POST /stop` · `GET /switches` · `POST /run/{test_id}` · `POST /run-all` · `POST /run/flash` · `GET /camera/frame` · `GET /report` · `DELETE /report` · Markdown/JSON report downloads.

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

Commands are delivered **at-least-once** via the `/sync` heartbeat response (pending → delivered → acked), with a TTL for expiration and idempotent ACK handling. Supported command types: `locate` (blink CAM LED) and `reset-counts`.

---

## Configuration (Environment Variables)

| Variable | Default | Scope |
|----------|---------|-------|
| `MOCK` | `0` | Core — skip model, return cycling mock predictions |
| `HOST` / `PORT` | `0.0.0.0` / `8000` | Core — bind address |
| `TEST_TOKEN` | `smartcart-test-token-change-me` | Test API shared token |
| `TEST_WROOM_HOST` / `TEST_CAM_HOST` | `smartcart-wroom.local` / `smartcart-cam.local` | Test system — device targets (mDNS or IP) |
| `DEVICE_KEY` | `smartcart-fleet-device-key` | Fleet device authentication |
| `DASH_PASSWORD` | *(empty → public)* | Fleet dashboard login |
| `FLEET_SECRET_KEY` | dev default | Session cookie signing |
| `FLEET_DB` | `ServerV3/data/fleet.db` | Fleet SQLite path |
| `AUTO_REGISTER` / `MAX_BASKETS` | `1` / `50` | Fleet registration & quota |
| `RATE_LIMIT_SYNC` | `30` | Sync requests / min |
| `COMMAND_TTL_S` | `86400` | Command time-to-live |
| `FLEET_RETENTION_DAYS` | `90` | Event retention window |
| `SYNC_INTERVAL_S` | `100` | Server offline-window basis — a basket is marked offline after 3× this value (the CAM itself heartbeats every 15 s) |

---

## Security Notes

- **Device authentication** — `/api/baskets/sync` requires `X-Device-Key`, compared in constant time (`hmac.compare_digest`), with brute-force rate limiting.
- **Dashboard protection** — set `DASH_PASSWORD` to require an HMAC-signed session cookie (`httponly`, `samesite=lax`).
- **Rate limiting** — login (5/min), device auth failures (10/min), and sync (per IP + per basket).
- **Secrets hygiene** — `secrets.h`, `*.env`, model weights (`*.pt`), and databases are excluded via `.gitignore`.
- **Input validation** — strict Pydantic models (`extra="forbid"`), basket-id regex `^SC-[0-9A-F]{6}$`, and an 8 KB body cap.

---

## Design Principles

1. **Server decides** — the server chooses `open`/`reject` and the target door; firmware never re-decides.
2. **Never mix UART protocols** — normal mode is forward-only; `TEST:*` traffic is reserved for test mode.
3. **No blocking in the main loop** — no `pulseIn()` or long `delay()`; the HC-SR04 uses a hardware interrupt on GPIO 15 with watchdog guards.
4. **CAM UART silence** — no debug prints on UART0 in CAM production code.
5. **Safety override** — the WROOM halts servos at limit switches or its configured travel timeout, unconditionally.
6. **Scan display minimum duration** — retain the LCD "Scanning..." message and audio for **≥ 700 ms** for user perception.
7. **Document preservation** — keep existing hardware mappings and comments intact.

---

## Documentation

Authoritative engineering documentation lives under [`DOC/`](file:///d:/Project/Multi%20project%20integration/SmartBasket/Final_Project_V3/DOC/0-INDEX.md):

| Folder | Focus |
|--------|-------|
| `DOC/architecture/` | Overview, hardware pins, network topology, protocol contract |
| `DOC/systems/` | Deep dives: WROOM, CAM, ServerV3, Web Dashboard |
| `DOC/workflow/` | Normal cycle, test mode, Microbus, dev commands |
| `DOC/rules/` | Change protocol, server/hardware/UART/web rules, known traps |
| `DOC/decisions/` | Architecture Decision Records (ADRs) |
| `DOC/plan/` | Feature roadmaps & bug-fix plans |
| `DOC/changelog/` | Historical change log |
| `DOC/report/` | Performance benchmarks & audits |

Any change must follow [`AGENTS.md`](file:///d:/Project/Multi%20project%20integration/SmartBasket/Final_Project_V3/AGENTS.md): read the required files first, update the protocol contract on interface changes, record an ADR before architectural changes, and write a changelog entry.

---

## Troubleshooting

| Symptom | Likely Cause | Resolution |
|---------|--------------|------------|
| CAM never sees the WROOM | Mismatched UART pins / baud | Verify `GPIO 16/17` ↔ CAM `GPIO 1/3` and 115200 baud |
| `ERROR:SERVER_TIMEOUT` from CAM | Server unreachable | Check `SERVER_URL`, PC LAN IP, firewall, and that port 8000 is listening |
| Items rejected constantly | Low confidence or unassigned class | Check the basket's `door_mapping` and `confidence_thresholds` in the dashboard |
| Dashboard empty after sync | Device key mismatch | Ensure the CAM's `DEVICE_KEY` matches the server's `DEVICE_KEY` |
| Servo never stops | Limit switch not triggering | Inspect the matching Open/Close switch wiring and COM port mapping |
| No network at all | CAM in provisioning mode | Connect to `SmartBasket-Setup-*` and re-enter 2.4 GHz Wi-Fi credentials (5 GHz unsupported) |

---

## Contributing

1. Branch from `main`.
2. Keep firmware changes non-blocking and free of UART debug output.
3. Rebuild the web bundle (`manage.ps1 build-web`) when touching the dashboard.
4. Update `DOC/architecture/PROTOCOL_CONTRACT.md` and add a `DOC/changelog/` entry for any contract change.
5. Describe hardware-dependent changes and any pin remaps in your pull request.

---

## License

This project is licensed under the **Apache License 2.0**.

See the full license text in the [`LICENSE`](LICENSE) file.

**Copyright 2026 MOHAMED020EGY01**
