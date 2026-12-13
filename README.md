<div align="center">

# ♻️ Smart Cart AI — Recycling System

**نظام سلة ذكية بالذكاء الاصطناعي لفرز المواد القابلة لإعادة التدوير تلقائياً**

An AI-powered smart recycling bin that **identifies** waste materials (can · glass · bottle) using real-time **YOLOv8 Instance Segmentation**, automatically opens the correct servo-driven door, and provides visual (LCD) + audio (MP3) feedback — all orchestrated across a dual-microcontroller architecture with a full-stack web dashboard.

[![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev)
[![PlatformIO](https://img.shields.io/badge/PlatformIO-ESP32-FF7F00?logo=platformio&logoColor=white)](https://platformio.org)
[![YOLOv8](https://img.shields.io/badge/YOLOv8-Ultralytics-6C3483?logo=ultralytics)](https://docs.ultralytics.com)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

</div>

---

## 📋 Table of Contents

- [System Overview](#-system-overview)
- [Architecture](#-architecture)
- [Hardware Components](#-hardware-components)
- [Project Structure](#-project-structure)
- [Prerequisites](#-prerequisites)
- [Quick Start](#-quick-start)
- [Configuration](#-configuration)
- [Management CLI](#-management-cli)
- [Web Dashboard](#-web-dashboard)
- [UART Protocol](#-uart-protocol)
- [Operating Modes](#-operating-modes)
- [API Reference](#-api-reference)
- [Documentation](#-documentation)
- [Troubleshooting](#-troubleshooting)
- [Contributing](#-contributing)

---

## 🔭 System Overview

The Smart Cart is an **end-to-end automated recycling solution** built as a graduation project. When a user approaches the bin with a recyclable item:

1. **Ultrasonic sensor** detects the object (< 50 cm)
2. **ESP32-CAM** captures a JPEG frame
3. **FastAPI server** runs YOLOv8 segmentation inference on CUDA
4. **Classification result** (`can` / `glass` / `bottle`) is sent back
5. **Servo motor** opens the matching compartment door
6. **Limit switches** confirm full door travel
7. **LCD display** and **MP3 audio** provide user feedback
8. The door closes automatically and the system resets

> The entire cycle completes in under **3 seconds** on CUDA-enabled hardware.

---

## 🏗 Architecture

The system follows a **dual-microcontroller** design with strict separation of concerns:

```
┌─────────────────────────────────────────────────────────────┐
│                    Web Browser / Dashboard                   │
│               React 19 + TypeScript + Vite                  │
└──────────────────────────┬──────────────────────────────────┘
                           │ HTTP (Port 8000)
                           ▼
┌─────────────────────────────────────────────────────────────┐
│                   FastAPI ServerV3 (Edge PC)                │
│  • YOLOv8 Instance Segmentation (CUDA)                      │
│  • Fleet Management (SQLite)                                │
│  • Hardware Diagnostics Proxy                               │
│  • POST /scan → AI Inference                                │
└──────────────────────────┬──────────────────────────────────┘
                           │ HTTP / Wi-Fi 2.4 GHz
                           ▼
┌─────────────────────────────────────────────────────────────┐
│              ESP32-CAM — "The Eye & Gateway"                │
│  • OV2640 Camera (JPEG capture)                             │
│  • HTTP Client (uploads frames to /scan)                    │
│  • HTTP Server (:80) (test proxy)                           │
│  • Wi-Fi connected                                          │
└──────────────────────────┬──────────────────────────────────┘
                           │ 3.3V Hardware UART (115200 baud)
                           ▼
┌─────────────────────────────────────────────────────────────┐
│            ESP32-WROOM-32U — "The Physical Body"            │
│  • 3 Servo Motors (CAN / GLASS / BOTTLE doors)              │
│  • 6 Limit Switches (open/close confirmation)               │
│  • HC-SR04 Ultrasonic Sensor (non-blocking interrupt)       │
│  • 16×2 I2C LCD Display                                     │
│  • DFPlayer Mini MP3 Module                                 │
│  • ⚡ Air-gapped: No Wi-Fi, No Bluetooth                   │
└─────────────────────────────────────────────────────────────┘
```

### Key Design Decisions

| Principle | Rationale |
|---|---|
| **Air-gapped WROOM** | Physical actuators are immune to network lag, disconnections, or remote attacks |
| **Forward-only event bus** | In Normal Mode, telemetry rides on the natural sorting sequence — no polling |
| **Shared UART protocol** | Single header file (`shared/uart_protocol.h`) is the source of truth for both firmwares |
| **Modular firmware** | Each subsystem (servo, switches, LCD, MP3, UART) is a separate module |

---

## 🔧 Hardware Components

### Bill of Materials

| Component | Quantity | Purpose |
|---|:---:|---|
| ESP32-WROOM-32U (38-pin) | 1 | Main controller — actuators & sensors |
| ESP32-CAM (AI-Thinker) | 1 | Camera & Wi-Fi gateway |
| OV2640 Camera Module | 1 | Image capture (bundled with ESP32-CAM) |
| MG996R Servo Motors | 3 | Door actuation (CAN / GLASS / BOTTLE) |
| HC-SR04 Ultrasonic Sensor | 1 | Proximity detection |
| Limit Switches | 6 | Door open/close confirmation (2 per door) |
| 16×2 I2C LCD (PCF8574) | 1 | User status display |
| DFPlayer Mini + Speaker | 1 | Audio feedback (MP3 playback) |
| FTDI USB-TTL Adapter | 1 | Flashing ESP32-CAM |
| 5V Power Supply | 1 | Servo & peripheral power |
| 3.3V ↔ 5V Level Shifter | 1 | UART & PWM signal conversion |

### Pin Mapping

<details>
<summary><b>ESP32-WROOM-32U Pinout</b></summary>

| Function | GPIO | Notes |
|---|:---:|---|
| HC-SR04 TRIG | 5 | Output |
| HC-SR04 ECHO | 15 | Input via voltage divider + HW interrupt |
| UART2 RX (from CAM) | 16 | HardwareSerial(2) |
| UART2 TX (to CAM) | 17 | HardwareSerial(2) |
| Servo CAN | 25 | LEDC PWM |
| Servo GLASS | 26 | LEDC PWM |
| Servo BOTTLE | 27 | LEDC PWM |
| Switch CAN Open/Close | 18 / 19 | Active LOW, internal pull-up |
| Switch GLASS Open/Close | 23 / 4 | Active LOW, internal pull-up |
| Switch BOTTLE Open/Close | 13 / 14 | Active LOW, internal pull-up |
| I2C SDA / SCL | 21 / 22 | LCD at address `0x27` |
| MP3 Serial RX / TX | 33 / 32 | HardwareSerial(1) → DFPlayer |

</details>

<details>
<summary><b>ESP32-CAM Pinout</b></summary>

| Function | GPIO | Notes |
|---|:---:|---|
| UART0 RX (U0RXD) | 3 | ← WROOM GPIO 17 |
| UART0 TX (U0TXD) | 1 | → WROOM GPIO 16 |
| Camera Bus | D0–D7, XCLK, PCLK, VSYNC, HREF | OV2640 parallel interface |
| SCCB (I2C) | SIOD (26) / SIOC (27) | Camera control bus |
| Flash LED | 4 | Optional |

> ⚠️ **UART0 is shared with the WROOM link.** No `Serial.print()` in production code!

</details>

---

## 📁 Project Structure

```
Final_Project_V2/
├── firmware_main/              # ESP32-WROOM firmware (PlatformIO)
│   ├── platformio.ini
│   └── src/
│       ├── main.cpp
│       ├── CONFIG/             # Pin definitions & system constants
│       ├── HC-SR04/            # Ultrasonic sensor (non-blocking interrupt)
│       ├── LCD/                # I2C LCD display driver
│       ├── MP3/                # DFPlayer Mini audio controller
│       ├── SERVO/              # 3-channel servo manager
│       ├── SWITCHES/           # 6 limit switch reader
│       ├── UART/               # UART2 message handler
│       └── WORKFLOW/           # Main FSM (State Machine)
│
├── firmware_cam/               # ESP32-CAM firmware (PlatformIO)
│   ├── platformio.ini
│   ├── partitions.csv
│   └── src/
│       ├── main.cpp
│       ├── AI/                 # HTTP client → POST /scan
│       ├── CAMERA/             # OV2640 init & capture
│       ├── CONFIG/             # Wi-Fi secrets & system config
│       ├── HC-SR04/            # Distance reader (CAM-side)
│       ├── TEST/               # Test mode proxy handler
│       ├── UART/               # UART0 message handler
│       ├── WIFI/               # Wi-Fi connection manager
│       └── WORKFLOW/           # CAM-side state machine
│
├── ServerV3/                   # FastAPI AI Server
│   ├── main.py                 # Application entry point
│   ├── requirements.txt        # Python dependencies
│   ├── Ai/Model/               # YOLOv8 model weights (best.pt)
│   ├── app/
│   │   ├── core/               # Inference routes, model loader, config
│   │   ├── fleet/              # Multi-basket fleet management + SQLite
│   │   └── test_system/        # Diagnostic mode routes & simulator
│   ├── data/                   # SQLite DB & scan images (git-ignored)
│   ├── tools/                  # Utility scripts (seed, simulate, capture)
│   └── web/                    # React 19 + TypeScript Dashboard
│       ├── src/
│       │   ├── components/     # Header, KPI, BasketList, Diagnostics, etc.
│       │   └── App.tsx         # Main application component
│       ├── package.json
│       └── vite.config.js
│
├── shared/                     # Cross-firmware shared code
│   └── uart_protocol.h        # Single source of truth for UART messages
│
├── Sound/                      # Audio assets for DFPlayer Mini
│   ├── mp3/                    # MP3 format (for DFPlayer)
│   └── *.wav                   # WAV source files
│
├── AGENTS/                     # AI Agent documentation
├── DOC/                        # Technical documentation & plans
├── manage.ps1                  # Unified CLI launcher
└── .gitignore
```

---

## 📦 Prerequisites

### Software

| Tool | Version | Purpose |
|---|---|---|
| **Python** | 3.12+ | FastAPI server & YOLOv8 |
| **Node.js** | 20+ | React dashboard build |
| **PlatformIO** | Latest | ESP32 firmware compilation |
| **CUDA Toolkit** | 11.8+ | GPU inference (optional, CPU fallback available) |

### Hardware

- NVIDIA GPU with CUDA support (recommended for real-time inference)
- USB cable for ESP32-WROOM (Micro-USB)
- FTDI USB-TTL adapter for ESP32-CAM flashing
- 2.4 GHz Wi-Fi network

---

## 🚀 Quick Start

### 1. Clone the Repository

```bash
git clone https://github.com/<your-username>/smart-cart-ai.git
cd smart-cart-ai
```

### 2. Configure Wi-Fi Credentials

```bash
cp firmware_cam/src/CONFIG/secrets.example.h firmware_cam/src/CONFIG/secrets.h
```

Edit `secrets.h` with your network details:

```cpp
namespace Secrets {
    constexpr const char* WIFI_SSID     = "YourWiFiName";
    constexpr const char* WIFI_PASSWORD = "YourPassword";
    constexpr const char* SERVER_URL    = "http://192.168.1.100:8000";
}
```

### 3. Install Server Dependencies

```bash
cd ServerV3
pip install -r requirements.txt
```

### 4. Place YOLOv8 Model

Download or train your YOLOv8 segmentation model and place it at:

```
ServerV3/Ai/Model/best.pt
```

### 5. Build the Web Dashboard

```bash
cd ServerV3/web
npm install
npm run build
```

### 6. Flash the Firmware

```powershell
# Flash ESP32-WROOM (auto-reset via USB)
.\manage.ps1 -Action flash-main

# Flash ESP32-CAM (GPIO0 → GND, then press RST)
.\manage.ps1 -Action flash-cam -Port COM3
```

### 7. Start the Server

```powershell
# Production mode (real hardware + YOLO)
.\manage.ps1 -Action run-prod

# Test / simulator mode (no hardware needed)
.\manage.ps1 -Action run-test
```

Open **http://localhost:8000/dashboard** in your browser 🎉

---

## ⚙️ Configuration

### Environment Variables

| Variable | Default | Description |
|---|---|---|
| `TEST_SIM` | `0` | `1` = Simulator mode (no hardware required) |
| `MOCK` | `0` | `1` = Skip YOLO model, return cycling mock predictions |
| `TEST_WROOM_HOST` | — | IP address of ESP32-WROOM (Test Mode) |
| `TEST_CAM_HOST` | — | IP address of ESP32-CAM |
| `APP_HOST` | `0.0.0.0` | Server bind address |
| `APP_PORT` | `8000` | Server bind port |

### Firmware Configuration

| File | Purpose |
|---|---|
| `firmware_cam/src/CONFIG/secrets.h` | Wi-Fi SSID, password, server URL (**git-ignored**) |
| `firmware_cam/src/CONFIG/system_config.h` | Timeouts, thresholds, retry counts |
| `firmware_main/src/CONFIG/pins.h` | GPIO pin assignments |
| `shared/uart_protocol.h` | UART message definitions |

---

## 🛠 Management CLI

The `manage.ps1` script is the unified launcher for all project operations:

```powershell
.\manage.ps1 <command> [Port]
```

| Command | Description |
|---|---|
| `flash-cam [Port]` | Build & flash ESP32-CAM firmware |
| `flash-main [Port]` | Build & flash ESP32-WROOM-32U firmware |
| `monitor [Port]` | Open Serial Monitor at 115200 baud |
| `ports` | Detect and list available COM serial ports |
| `build-web` | Build React 19 + TypeScript dashboard (`npm run build`) |
| `dev-web` | Start Vite development server with HMR |
| `run-prod` | Start server in Production Mode (YOLO + Real Hardware) |
| `run-test` | Start server in Diagnostic / Simulator Mode |
| `seed-demo` | Seed realistic demo fleet data into SQLite |
| `clean` | Remove PlatformIO and Web build caches |
| `help` | Show all available commands |

---

## 🖥 Web Dashboard

The React dashboard provides two main views:

### Fleet Management Tab (`/dashboard`)
- **KPI Cards** — Live statistics across all baskets
- **Basket List** — Filterable, sortable table of all connected baskets
- **Basket Detail** — Individual basket info, fill levels, and history
- **Activity Feed** — Real-time event stream

### Hardware Diagnostics Tab (`/test`)
- **Servo Control** — Manual open/close each door
- **Limit Switch Monitor** — Live state of all 6 switches
- **Ultrasonic Sensor** — Live distance readings
- **LCD Test** — Send custom messages to the display
- **MP3 Test** — Play specific audio tracks
- **Emergency Stop** — Halt all actuators immediately

---

## 📡 UART Protocol

Communication between ESP32-CAM and ESP32-WROOM uses a text-based, newline-terminated protocol at **115200 baud, 3.3V**. The single source of truth is [`shared/uart_protocol.h`](shared/uart_protocol.h).

### Normal Mode Messages

| Direction | Message | Purpose |
|---|---|---|
| WROOM → CAM | `CAPTURE` | Trigger camera capture (includes telemetry) |
| CAM → WROOM | `PROCESS` | Frame captured, uploading to server |
| CAM → WROOM | `RESULT:CAN` | Classification: aluminium can |
| CAM → WROOM | `RESULT:GLASS` | Classification: glass |
| CAM → WROOM | `RESULT:BOTTLE` | Classification: plastic bottle |
| CAM → WROOM | `RESULT:REJECT` | Below confidence threshold |
| CAM → WROOM | `ERROR:<code>` | Error (WIFI, CAM_FAIL, SERVER_TIMEOUT, etc.) |
| WROOM → CAM | `BUSY` | Door cycle in progress |
| WROOM → CAM | `READY` | Cycle complete, system reset |

### Diagnostic Mode Commands

| Command | Response | Purpose |
|---|---|---|
| `TEST:ENTER` | — | Enter test mode, pause FSM |
| `TEST:EXIT` | — | Exit test mode, home all doors |
| `TEST:SWITCHES` | `RESP:{...}` | Snapshot of all 6 switch states |
| `TEST:DISTANCE` | `RESP:{...}` | HC-SR04 reading |
| `TEST:SERVO:<door>:<action>` | `RESP:{...}` | Jog a servo |
| `TEST:LCD:<preset>` | `RESP:{...}` | Test display |
| `TEST:MP3:<track>:<vol>` | `RESP:{...}` | Test audio |
| `TEST:STOP` | `RESP:{...}` | Emergency stop |

---

## 🔄 Operating Modes

The system operates in one of two **mutually exclusive** modes:

### Normal Basket Mode (Default)
- HC-SR04 auto-triggers the sorting sequence
- Communication is **forward-only** (WROOM → CAM → Server → CAM → WROOM)
- No polling or reverse queries over UART

### Test & Diagnostic Mode
- Entered via Web UI or API (`POST /api/test/mode/enter`)
- HC-SR04 auto-trigger is disabled
- UART bus becomes **bidirectional request/response**
- Developer can manually test each subsystem
- Exiting runs a homing routine to safely close all doors

---

## 📚 API Reference

### Core Endpoints

| Method | Path | Description |
|---|---|---|
| `POST` | `/scan` | Upload JPEG frame → YOLOv8 inference → returns `{class, confidence}` |
| `GET` | `/health` | Server health check |

### Fleet Management

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/baskets` | List all registered baskets |
| `GET` | `/api/baskets/{id}` | Get basket details |
| `GET` | `/api/baskets/summary` | Fleet-wide statistics |

### Hardware Diagnostics

| Method | Path | Description |
|---|---|---|
| `POST` | `/api/test/mode/enter` | Enter test mode |
| `POST` | `/api/test/mode/exit` | Exit test mode (triggers homing) |
| `POST` | `/api/test/run/{test}` | Run a specific diagnostic test |

### Web Dashboard

| Method | Path | Description |
|---|---|---|
| `GET` | `/` or `/dashboard` | Fleet management dashboard |
| `GET` | `/test` | Hardware diagnostics workbench |

---

## 📖 Documentation

Comprehensive technical documentation is organized in two directories:

| Directory | Purpose |
|---|---|
| [`AGENTS/`](AGENTS/) | AI agent operational handbook — architecture, workflows, system references |
| [`DOC/`](DOC/) | Development docs — refactoring plans, modification logs, test procedures |

### Key Documents

- [`AGENTS/1-ARCHITECTURE/OVERVIEW.md`](AGENTS/1-ARCHITECTURE/OVERVIEW.md) — System philosophy & controller segregation
- [`AGENTS/2-WORKFLOWS/NORMAL_BASKET_CYCLE.md`](AGENTS/2-WORKFLOWS/NORMAL_BASKET_CYCLE.md) — Step-by-step sorting sequence
- [`AGENTS/2-WORKFLOWS/TEST_DIAGNOSTIC_MODE.md`](AGENTS/2-WORKFLOWS/TEST_DIAGNOSTIC_MODE.md) — Diagnostic protocol & safety
- [`DOC/1-architecture_and_workflow.md`](DOC/1-architecture_and_workflow.md) — Full architecture deep dive

---

## 🔍 Troubleshooting

<details>
<summary><b>Server: "React build not found"</b></summary>

Build the web UI first:
```bash
cd ServerV3/web && npm install && npm run build
```
</details>

<details>
<summary><b>ESP32-CAM won't flash</b></summary>

1. Connect **GPIO 0 → GND** (flash mode)
2. Connect FTDI adapter: VCC=5V, GND, TX→U0R, RX→U0T
3. Press the **RST** button on the ESP32-CAM
4. Run `.\manage.ps1 -Action flash-cam -Port COMx`
5. After flashing, **disconnect GPIO 0 from GND** and press RST again
</details>

<details>
<summary><b>UART communication not working</b></summary>

- Verify **common GND** between WROOM and CAM
- Check wiring: WROOM GPIO 16 (RX2) ↔ CAM GPIO 1 (TX), WROOM GPIO 17 (TX2) ↔ CAM GPIO 3 (RX)
- Ensure no `Serial.print()` in CAM production code
- Verify baud rate is **115200** on both sides
</details>

<details>
<summary><b>YOLO model not loading</b></summary>

- Place `best.pt` at `ServerV3/Ai/Model/best.pt`
- Verify CUDA is available: `python -c "import torch; print(torch.cuda.is_available())"`
- CPU fallback works but is slower — set `MOCK=1` for testing without a model
</details>

<details>
<summary><b>Servo doors not responding</b></summary>

- Verify 5V external power supply is connected to servos
- Check 3.3V → 5V level shifter on PWM lines
- Use Test Mode (`/test`) to jog individual servos
- Confirm limit switches are wired Active LOW with internal pull-ups
</details>

---

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

### Code Guidelines

- **WROOM firmware**: No blocking calls (`delay()`, `pulseIn()`) in the main loop
- **CAM firmware**: Zero `Serial.print()` in production — UART0 is the WROOM link
- **Server**: Follow FastAPI best practices, type hints required
- **Web UI**: TypeScript strict mode, responsive design, RTL support

---

## 📄 License

This project is part of a graduation project. See [LICENSE](LICENSE) for details.

---

<div align="center">

**Built with ❤️ using ESP32, YOLOv8, FastAPI, and React**

صنعاء · جامعة صنعاء

</div>
