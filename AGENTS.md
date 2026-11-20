# Smart Cart AI System - AI Agents Operational Handbook

This document is the single source-of-truth reference for AI assistants and developers working on the **Smart Cart AI Recycling System** (`CameraWebServer`).

---

## 1. Project High-Level Overview

The system is an automated, AI-driven smart recycling bin that identifies recyclable waste (`can`, `glass`, `bottle`), opens the dedicated servo-driven door, confirms door travel with limit switches, and provides visual (LCD) and audio (MP3) feedback.

### Architectural Split:
* **ESP32-WROOM-32U ("The Physical Body")**: Air-gapped microcontroller. Drives 3 Servos, 6 Limit Switches, 16x2 I2C LCD, DFPlayer Mini MP3, and HC-SR04 ultrasonic sensor. No Wi-Fi or Bluetooth enabled.
* **ESP32-CAM ("The Eye & Gateway")**: Connects to 2.4 GHz Wi-Fi. Hosts OV2640 camera, proxies HTTP diagnostic requests from Server to WROOM, and uploads captured frames to FastAPI.
* **ServerV3 (FastAPI + YOLOv8)**: Edge server running YOLOv8 Instance Segmentation (`ServerV3/Ai/Model/best.pt`) on CUDA, storing fleet data in SQLite, and serving the React Web Dashboard.
* **Web UI (React + Vite)**: Fleet monitoring and hardware diagnostic workbench (`/dashboard`).

---

## 2. Hardware Pinout Map

### ESP32-WROOM-32U (`firmware_main/src/CONFIG/pins.h`)
* `GPIO 5`  : HC-SR04 TRIG (Output)
* `GPIO 15` : HC-SR04 ECHO (Input via level divider + Non-blocking Hardware Interrupt)
* `GPIO 16` : UART2 RX (Connects to CAM GPIO 1 TX)
* `GPIO 17` : UART2 TX (Connects to CAM GPIO 3 RX)
* `GPIO 25` : Servo CAN (LEDC PWM)
* `GPIO 26` : Servo GLASS (LEDC PWM)
* `GPIO 27` : Servo BOTTLE (LEDC PWM)
* `GPIO 18 / 19` : Switch CAN Open / Close (Active LOW, internal pull-up)
* `GPIO 23 / 4`  : Switch GLASS Open / Close (Active LOW, internal pull-up)
* `GPIO 13 / 14` : Switch BOTTLE Open / Close (Active LOW, internal pull-up)
* `GPIO 21 / 22` : I2C SDA / SCL (PCF8574 LCD at `0x27`)
* `GPIO 33 / 32` : MP3 Serial RX / TX (HardwareSerial(1) to DFPlayer Mini)

### ESP32-CAM (`firmware_cam/src/CONFIG/system_config.h`)
* `GPIO 3`  : U0RXD (Connects to WROOM GPIO 17 TX)
* `GPIO 1`  : U0TXD (Connects to WROOM GPIO 16 RX)
* `OV2640`  : Dedicated D0-D7, XCLK, PCLK, VSYNC, HREF, SIOD, SIOC bus.
* **Critical Rule**: Zero debug `Serial.print` in production code. UART0 is exclusively wired to WROOM.

---

## 3. Communication Architecture & Workflows

### Operating Modes:
The system operates strictly in one of two mutually exclusive modes:
1. **Normal Basket Mode (Default)**
2. **Test & Diagnostic Mode**

```
                  ┌──────────────────────────────┐
                  │   Normal Basket Mode (FSM)   │
                  │   Forward Event-Driven Only  │
                  └──────────────┬───────────────┘
                                 │
                   User clicks "Enter Test Mode"
                                 │
                                 ▼
                  ┌──────────────────────────────┐
                  │    Test Diagnostic Mode      │
                  │    Direct UART Command Bus   │
                  └──────────────────────────────┘
```

---

## 4. Normal Basket Lifecycle (The Microbus Event Stream)

In normal operation, **no reverse polling occurs over UART**. The CAM and Dashboard never query WROOM for status or switches. All telemetry rides forward on the natural sorting sequence ("The Microbus Pattern").

```mermaid
sequenceDiagram
    autonumber
    User->>WROOM: Approaches item (< 50cm to HC-SR04)
    Note over WROOM: Non-blocking interrupt detects stable presence
    WROOM->>WROOM: LCD "Scanning...", plays MP3 Scan sound
    WROOM->>CAM: UART: CAPTURE (includes switches & distance state)
    CAM->>CAM: Captures OV2640 JPEG frame
    CAM->>WROOM: UART: PROCESS
    Note over WROOM: Retains "Scanning..." for at least 700ms, then displays "Processing..."
    CAM->>Server: HTTP POST /scan (Raw JPEG multipart)
    Note over Server: YOLOv8 Segment infers class (can / glass / bottle)
    Server-->>CAM: HTTP 200 {class: "can", confidence: 0.95}
    CAM->>WROOM: UART: RESULT:CAN
    WROOM->>WROOM: Drives CAN Servo to OPEN
    WROOM-->>WROOM: Open Limit Switch pressed -> Stop Servo
    Note over WROOM: Delay DOOR_WAIT_OPEN_MS (1500ms)
    WROOM->>WROOM: Drives CAN Servo to CLOSE
    WROOM-->>WROOM: Close Limit Switch pressed -> Stop Servo
    WROOM->>WROOM: Displays "Thank You!", plays Thanks audio
    WROOM->>CAM: UART: READY (resets cycle)
```

---

## 5. Test Diagnostic Mode (Isolated Sandbox)

When a developer clicks **"دخول وضع الاختبار (Test Mode)"** on the Web UI:
1. Web UI calls `POST /api/test/mode/enter`.
2. Server relays request to CAM HTTP `:80/test/mode/enter`.
3. CAM sends `TEST:ENTER` over UART to WROOM.
4. WROOM pauses FSM in `State::TEST` and disables HC-SR04 automatic triggering.
5. The UART bus is now safe for point-to-point diagnostic queries:
   * `TEST:DISTANCE` -> HC-SR04 multi-sample reading (non-blocking).
   * `TEST:SWITCHES` -> Snapshot of all 6 limit switch states.
   * `TEST:SERVO:<door>:<action>` -> Direct servo jog commands.
   * `TEST:LCD:<preset>` -> Test display strings.
   * `TEST:MP3:<track>:<vol>` -> Test audio triggers.
   * `TEST:STOP` -> Emergency all-actuator halt.
6. When exiting (`POST /api/test/mode/exit`), WROOM executes homing routine (`State::HOMING`) to close all doors securely, then re-enables HC-SR04 and returns to `State::READY`.

---

## 6. Directory Map & Modular Documentation

Detailed technical references are categorized inside the `AGENTS/` directory:

```
AGENTS/
├── 0-INDEX.md                     # Master index and navigation map
├── 1-ARCHITECTURE/
│   ├── OVERVIEW.md                # System philosophy and controller segregation
│   ├── HARDWARE_PINS.md           # Pinout specification and hardware converters
│   └── NETWORK_TOPOLOGY.md        # Network addresses, port bindings, and routing
├── 2-WORKFLOWS/
│   ├── NORMAL_BASKET_CYCLE.md     # Detailed step-by-step normal sorting sequence
│   ├── TEST_DIAGNOSTIC_MODE.md    # Sandboxed testing protocol and safety interlocks
│   └── EVENT_BUS_MICROBUS.md      # Forward telemetry piggybacking specification
└── 3-SYSTEMS/
    ├── FIRMWARE_MAIN_WROOM.md     # WROOM FSM, interrupts, and actuator control
    ├── FIRMWARE_CAM.md            # CAM optical drivers, HTTP client, and proxy
    ├── SERVERV3_FASTAPI_AI.md     # FastAPI YOLO segmentation & fleet manager
    └── WEB_DASHBOARD.md           # Responsive React diagnostics & live meters
└── 4-ROADMAP_REPAIRS/
    ├── 1-CURRENT_ISSUES.md        # Root-cause analysis of bus contention & blocking
    ├── 2-PROPOSED_FIX_ARCHITECTURE.md # Microbus unidirectional stream blueprint
    └── 3-STEP_BY_STEP_IMPLEMENTATION.md # Exact code tasks across WROOM, CAM, Server, Web
```

---

## 7. Developer Cheat-Sheet & Commands

### Managing Processes & Compilations (`manage.ps1`)
* **Run Server (Production):**
  ```powershell
  powershell -File .\manage.ps1 -Action run-prod
  ```
* **Build Web UI:**
  ```powershell
  npm --prefix ServerV3/web run build
  ```
* **Compile & Flash WROOM (COM8):**
  ```powershell
  cd firmware_main
  platformio run -e esp32dev --target upload --upload-port COM8
  ```
* **Compile & Flash CAM:**
  ```powershell
  cd firmware_cam
  # Note: Connect GPIO 0 to GND before flashing, press Reset, then upload:
  platformio run -e esp32cam --target upload --upload-port <COM_PORT>
  ```

---

## 8. Critical System Rules for AI Agents

1. **Document Preservation**: Always keep existing comments and hardware mappings intact.
2. **Never Mix UART Protocols**:
   * Do not allow CAM or Server to poll WROOM with `TEST:*` commands during Normal Mode.
   * Normal Mode is forward-only; Test Mode is bidirectional request/response.
3. **No Blocking in Main Loop**:
   * Never use `pulseIn()` or long blocking `delay()` in WROOM main loop.
   * HC-SR04 uses hardware interrupts on GPIO 15 with watchdog guards.
4. **CAM UART Silence**:
   * Never introduce `Serial.printf` or `Serial.println` debug logs in CAM production code; it corrupts the shared WROOM UART bus.
5. **Scan Display Minimum Duration**:
   * Retain the LCD "Scanning..." message and audio for at least 700ms to guarantee user visual perception before transitioning to "Processing...".
6. **Responsive Web UI**:
   * Keep the Web Diagnostics tab fluid (`width: 100%`) and use high-contrast `ActionBtn` controls to ensure buttons are never hidden or clipped.
