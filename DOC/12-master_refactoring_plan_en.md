# Master System Architecture & Comprehensive Refactoring Plan

**Project:** Smart Cart AI Recycling System  
**Version:** 3.0 Production Architecture  
**AI Model:** YOLO26 (`best.pt`)  
**Target Date:** 2026-10-30  

---

## 1. Executive Summary & Core Architectural Changes

In this major release, the system has undergone a foundational restructuring to maximize real-time mechanical reliability, eliminate network bottlenecks, and strictly harmonize class labeling between the AI model and physical actuators:

1. **Network Topology Decoupling (Single Gateway Architecture):**
   * **ESP32-CAM (The Network Edge Gateway):** The **sole device** connected to the WiFi network and the central FastAPI server (`ServerV3`). It handles image acquisition, JPEG compression, and low-latency API inferencing (`POST /scan`).
   * **ESP32-MAIN (Air-Gapped Embedded Real-Time Controller):** Fully isolated from WiFi. All network stacks (`WiFiManager`, `TestServer`, and HTTP `FleetSync`) are permanently excised. The processor core is dedicated 100% to deterministic tasks: PWM servo driving, limit switch interrupt debouncing, 16x2 I2C LCD rendering, and DFPlayer MP3 audio feedback.
2. **Ultrasonic Sensor (HC-SR04) Migration:**
   * Transferred physically from ESP32-CAM to **ESP32-MAIN** on newly assigned dedicated GPIOs (`TRIG = GPIO 5`, `ECHO = GPIO 15`). The Main controller directly senses user presence and initiates the scanning pipeline.
3. **Class Nomenclature Standardization (`PLASTIC` $\rightarrow$ `BOTTLE`):**
   * Replaced all instances of `PLASTIC` across the UART protocol, firmware states, server database columns, and web dashboards with **`BOTTLE`** to match the YOLO26 model's native label (`can`, `glass`, `bottle`).
4. **Clean Code Rule (Strict 120-Line Maximum Per File):**
   * Every oversized source code file (`.cpp`, `.h`, `.py`) is surgically refactored and modularized into single-responsibility submodules, ensuring that no file exceeds **120 lines of code**.

---

## 2. Updated End-to-End Workflow

```mermaid
sequenceDiagram
    autonumber
    actor User as 👤 User / Object
    participant HC as 📡 HC-SR04 (GPIO 5/15)
    participant MAIN as ⚙️ ESP32-MAIN (Air-Gapped Body)
    participant CAM as 📷 ESP32-CAM (Network Eye)
    participant SRV as 🖥️ ServerV3 (YOLO26 Engine)
    participant ACT as 🚪 Actuators (Servos / LCD / MP3)

    Note over CAM,SRV: ESP32-CAM is the sole network device
    Note over MAIN: ESP32-MAIN has NO WiFi / 100% Deterministic

    User->>HC: Approaches cart (< 50cm)
    HC->>MAIN: 1.0s Continuous stability detected
    
    rect rgb(240, 248, 255)
        Note over MAIN,ACT: Phase 1: User Notification & Capture Trigger
        MAIN->>ACT: LCD: "Scanning..." + MP3 Scan Audio
        MAIN->>CAM: UART Command: "CAPTURE\n"
    end

    rect rgb(255, 250, 240)
        Note over CAM,SRV: Phase 2: Capture & YOLO26 Inference
        CAM->>CAM: OV2640 VGA JPEG Capture (PSRAM Buffer)
        MAIN->>ACT: LCD: "Analyzing AI..."
        CAM->>SRV: HTTP POST /scan (Raw JPEG Binary)
        SRV->>SRV: YOLO26 Model Inference (`best.pt`)
        SRV-->>CAM: HTTP 200 {"class_id": 2, "class": "bottle", "confidence": 0.94}
    end

    rect rgb(240, 255, 240)
        Note over CAM,MAIN: Phase 3: Direct Integer Switch & Decision Dispatch
        alt class_id == 0 (CAN)
            CAM->>MAIN: UART: "RESULT:CAN\n"
            MAIN->>ACT: Open CAN Door + Audio
        else class_id == 1 (GLASS)
            CAM->>MAIN: UART: "RESULT:GLASS\n"
            MAIN->>ACT: Open GLASS Door + Audio
        else class_id == 2 (BOTTLE)
            CAM->>MAIN: UART: "RESULT:BOTTLE\n"
            MAIN->>ACT: Open BOTTLE Door + Audio
        else class_id == -1 / Low Conf
            CAM->>MAIN: UART: "RESULT:REJECT\n"
            MAIN->>ACT: LCD: "REJECTED" + Beep Alert
        end
    end

    rect rgb(255, 245, 245)
        Note over MAIN,ACT: Phase 4: Mechanical Execution & Limit Switch Safety
        MAIN->>ACT: Drive Servo until OPEN Limit Switch hits
        Note over MAIN: Door remains open for 2.0s
        MAIN->>ACT: Drive Servo in reverse until CLOSE Limit Switch hits
        MAIN->>ACT: LCD: "Thank You!" + Success Chime
        Note over MAIN: 2.0s Cooldown Period
        MAIN->>CAM: UART: "READY\n"
        MAIN->>MAIN: Re-arm HC-SR04 for next object
    end
```

---

## 3. High-Level Flowchart

```mermaid
flowchart TD
    Start(["System Boot"]) --> InitMain["ESP32-MAIN:<br/>Auto-Homing Doors (CAN, GLASS, BOTTLE)"]
    Start --> InitCam["ESP32-CAM:<br/>Silent WiFi Connect & OV2640 Setup"]
    
    InitMain --> WaitHoming{"All doors closed<br/>& switches verified?"}
    WaitHoming -- "Yes" --> SendReady["MAIN sends READY to CAM"]
    InitCam --> WaitReady["CAM waits for READY"]
    SendReady -.-> WaitReady
    
    WaitReady --> SenseLoop["MAIN HC-SR04:<br/>Target < 50cm for 1.0s?"]
    SenseLoop -- "No" --> SenseLoop
    SenseLoop -- "Yes" --> TriggerCam["MAIN sends CAPTURE to CAM over UART"]
    
    TriggerCam --> Snap["CAM captures JPEG frame"]
    Snap --> Upload["CAM sends POST /scan to ServerV3"]
    Upload --> YOLO26["ServerV3:<br/>Runs YOLO26 (best.pt)"]
    
    YOLO26 --> FastJSON["Returns fast JSON:<br/>class_id (0, 1, 2, -1) & conf"]
    FastJSON --> CheckConf{"Confidence >= 70%?"}
    
    CheckConf -- "No / class_id = -1" --> SendReject["CAM sends RESULT:REJECT"]
    CheckConf -- "Yes" --> MatchID{"class_id value?"}
    
    MatchID -- "0 (CAN)" --> SendCan["CAM sends RESULT:CAN"]
    MatchID -- "1 (GLASS)" --> SendGlass["CAM sends RESULT:GLASS"]
    MatchID -- "2 (BOTTLE)" --> SendBottle["CAM sends RESULT:BOTTLE"]
    
    SendCan --> ActuateDoor["MAIN: Drives target servo open"]
    SendGlass --> ActuateDoor
    SendBottle --> ActuateDoor
    SendReject --> RejectFeedback["MAIN: LCD 'REJECTED' + buzzer"]
    
    ActuateDoor --> WaitOpen["Wait for OPEN Limit Switch"]
    WaitOpen --> Dwell["Hold open for 2.0s"]
    Dwell --> ReverseDoor["Drive servo in reverse"]
    ReverseDoor --> WaitClose["Wait for CLOSE Limit Switch"]
    
    WaitClose --> Thanks["LCD 'Thank You' + audio"]
    RejectFeedback --> Cooldown["2.0s System Cooldown"]
    Thanks --> Cooldown
    
    Cooldown --> BackToSense["MAIN sends READY to CAM & resumes HC-SR04"]
    BackToSense --> SenseLoop
```

---

## 4. Master Refactoring Directory Tree (Strict 120-Line Modular Architecture)

```text
CameraWebServer/
├── shared/
│   └── uart_protocol.h                 # [~35 lines] Universal protocol headers (RESULT:BOTTLE)
│
├── firmware_cam/                       # [Sole Network Gateway Device]
│   ├── platformio.ini                  # [~35 lines] Build configuration & production debug suppression
│   ├── partitions.csv                  # [6 lines] Flash partition table
│   └── src/
│       ├── main.cpp                    # [~35 lines] Entry point and non-blocking runtime loop
│       ├── AI/
│       │   ├── ai_types.h              # [~25 lines] DecisionClass Enum (CAN, GLASS, BOTTLE, REJECT)
│       │   ├── ai_client.h             # [~25 lines] HTTP Client headers
│       │   ├── ai_client.cpp           # [~75 lines] Raw JPEG HTTP POST upload execution
│       │   └── ai_parser.cpp           # [~65 lines] JSON parsing & clean switch-case on class_id
│       ├── CAMERA/
│       │   ├── camera_pins.h           # [~26 lines] OV2640 pin definitions (AI-Thinker)
│       │   ├── camera_config.h         # [~25 lines] Resolution & JPEG quality factor (Q=12)
│       │   ├── camera.h                # [~30 lines] Camera subsystem interface
│       │   ├── camera_init.cpp         # [~95 lines] I2C SCCB, PSRAM allocation, fallback clock
│       │   └── camera_capture.cpp      # [~65 lines] Frame capture and buffer release
│       ├── UART/
│       │   ├── uart_link.h             # [~30 lines] Serial channel interface
│       │   ├── uart_rx.cpp             # [~60 lines] Receives and parses MAIN signals (CAPTURE, READY)
│       │   └── uart_tx.cpp             # [~55 lines] Transmits protocol commands (RESULT:BOTTLE)
│       ├── WIFI/
│       │   ├── wifi.h                  # [~20 lines] WiFi manager interface
│       │   └── wifi.cpp                # [~70 lines] Silent background station connection & auto-reconnect
│       ├── WORKFLOW/
│       │   ├── workflow.h              # [~30 lines] State machine declarations
│       │   └── workflow.cpp            # [~95 lines] State coordinator without console pollution
│       └── TEST/                       # [Production Self-Test Capabilities]
│           ├── test_cam_pins.h         # [~25 lines] Hardware self-test pin definitions
│           ├── test_cam_hardware.cpp   # [~85 lines] Diagnostic memory and capture benchmark
│           └── test_uart_echo.cpp      # [~60 lines] Heartbeat PING/PONG diagnostic worker
│
├── firmware_main/                      # [Air-Gapped Embedded Real-Time Controller]
│   ├── platformio.ini                  # [~22 lines] Environment and mechanical library deps
│   └── src/
│       ├── main.cpp                    # [~30 lines] Hardware initialization and state dispatcher
│       ├── CONFIG/
│       │   ├── pins.h                  # [~40 lines] Pinout: HC-SR04 TRIG=5, ECHO=15, Servos, Switches
│       │   ├── switch_map.h            # [~40 lines] Limit switch definitions (BOTTLE mapping)
│       │   └── timing_config.h         # [~35 lines] Mechanical dwell, timeouts, cooldown values
│       ├── HC-SR04/                    # [Migrated to MAIN]
│       │   ├── hc_config.h             # [~20 lines] 50cm trigger threshold and ultrasonic timings
│       │   ├── hc.h                    # [~25 lines] Distance sensor interface
│       │   └── hc.cpp                  # [~80 lines] Non-blocking pulse timing & 1.0s stability filter
│       ├── SERVO/
│       │   ├── servo.h                 # [~30 lines] Continuous rotation servo interface
│       │   └── servo.cpp               # [~75 lines] LEDC PWM pulse generation (CAN, GLASS, BOTTLE)
│       ├── SWITCHES/
│       │   ├── switches.h              # [~25 lines] Debounced limit switch interface
│       │   └── switches.cpp            # [~70 lines] Reads limit switches and checks for mechanical faults
│       ├── LCD/
│       │   ├── lcd.h                   # [~25 lines] I2C 16x2 LCD display interface
│       │   └── lcd.cpp                 # [~85 lines] Renders status messages (Ready, Scanning, BOTTLE)
│       ├── MP3/
│       │   ├── mp3.h                   # [~30 lines] DFPlayer Mini sound module interface
│       │   └── mp3.cpp                 # [~70 lines] Serial trigger for feedback voice lines and chimes
│       ├── UART/
│       │   ├── uart_link.h             # [~35 lines] UART2 link interface (GPIO 16 RX / GPIO 17 TX)
│       │   ├── uart_rx.cpp             # [~80 lines] Command decoder: RESULT:CAN, GLASS, BOTTLE, REJECT
│       │   └── uart_tx.cpp             # [~45 lines] Handshake transmitter (CAPTURE, READY, BUSY)
│       ├── WORKFLOW/                   # [Refactored to obey <120 line rule]
│       │   ├── workflow.h              # [~35 lines] Workflow lifecycle declarations
│       │   ├── workflow_state.cpp      # [~95 lines] High-level state transitions and timers
│       │   ├── workflow_doors.cpp      # [~90 lines] Actuator motion sequencing & switch detection
│       │   └── workflow_homing.cpp     # [~70 lines] Power-on auto-homing sequence
│       └── TEST/                       # [In-Production Hardware Diagnostic Suite]
│           ├── test_switches.cpp       # [~75 lines] Automated fault-check for all 6 limit switches
│           ├── test_servos.cpp         # [~80 lines] 100ms jog tests to verify servo mechanical drive
│           ├── test_lcd_mp3.cpp        # [~65 lines] Screen pattern and sound generator test
│           └── test_hc_sr04.cpp        # [~70 lines] Continuous distance accuracy validation
│
└── ServerV3/                           # [YOLO26 Central AI & Fleet Management]
    ├── main.py                         # [~90 lines] FastAPI app instantiation and router inclusions
    ├── requirements.txt                # [11 lines] Production dependencies (FastAPI, PyTorch, Ultralytics)
    ├── Ai/
    │   └── Model/
    │       └── best.pt                 # YOLO26 production model weights (can, glass, bottle)
    ├── app/
    │   ├── core/                       # [YOLO26 Core Inference Pipeline]
    │   │   ├── config.py               # [~45 lines] TARGET_CLASSES = {"can", "glass", "bottle"}
    │   │   ├── schemas.py              # [~30 lines] Pydantic models: ScanResponse (class_id: int)
    │   │   ├── model.py                # [~85 lines] YOLO26 loader and fast inference executor
    │   │   └── routes.py               # [~80 lines] Endpoints: POST /scan, GET /health
    │   └── fleet/                      # [Fleet Management - Refactored to <120 lines]
    │       ├── config.py               # [~45 lines] SQLite path, JWT keys, fleet parameters
    │       ├── auth.py                 # [~110 lines] Dashboard session authentication
    │       ├── schemas.py              # [~75 lines] Fleet schema validation (count_bottle, fill_bottle)
    │       ├── router.py               # [~115 lines] REST API routes for fleet monitoring
    │       ├── static/                 # [Web Dashboard UI Assets]
    │       │   ├── index.html          # Web UI layout updated with BOTTLE gauges
    │       │   └── fleet.js            # Frontend logic updated to read count_bottle & fill_bottle
    │       └── db/                     # [Surgically split from old 810-line monolithic db.py]
    │           ├── db_connection.py    # [~45 lines] SQLite database connection & schema bootstrap
    │           ├── db_baskets.py       # [~95 lines] Basket metrics, capacities, and fill calculations
    │           └── db_events.py        # [~85 lines] Real-time audit log of sorting events
    └── test/                           # [Server-Side Automated Testing Pipeline]
        ├── test_inference.py           # [~65 lines] Unit test for POST /scan speed and integer schema
        ├── test_workflow_e2e.py        # [~90 lines] Full simulation of sort cycle (Scan -> Bottle -> Sync)
        ├── test_fleet_api.py           # [~80 lines] Integration test for fleet telemetry and quotas
        └── test_uart_proxy.py          # [~75 lines] Remote diagnostic forwarding through CAM to MAIN
```

---

## 5. Comprehensive Refactoring Roadmap

| Phase | Component | Detailed Action Items |
| :---: | :--- | :--- |
| **Phase 1** | **Universal Shared Layer** | 1. Update `shared/uart_protocol.h` to permanently delete `RESULT:PLASTIC` and enforce `RESULT:BOTTLE`.<br/>2. Add `CAPTURE` command sent from MAIN to CAM. |
| **Phase 2** | **ServerV3 (AI & DB)** | 1. Confirm `core_settings.TARGET_CLASSES` is strictly `{"can", "glass", "bottle"}`.<br/>2. Ensure `predict_image()` outputs integer `class_id`: `0=can, 1=glass, 2=bottle, -1=other`.<br/>3. Split `fleet/db.py` (810 lines) into `db_connection.py`, `db_baskets.py`, and `db_events.py` (<100 lines each).<br/>4. Update `fleet.js` and `index.html` UI elements to display "BOTTLE" instead of "PLASTIC". |
| **Phase 3** | **ESP32-MAIN Firmware** | 1. Excise `WiFiManager`, `TestServer`, and `FleetSync` from `main.cpp`.<br/>2. Move `HC-SR04` driver into `firmware_main` on pins `TRIG=5` and `ECHO=15`.<br/>3. Rename all servo, switch, and event symbols from `PLASTIC` to `BOTTLE`.<br/>4. Split `workflow.cpp` (363 lines) into `workflow_state.cpp`, `workflow_doors.cpp`, and `workflow_homing.cpp` (<100 lines each).<br/>5. Split `uart_link.cpp` (153 lines) into `uart_rx.cpp` and `uart_tx.cpp`. |
| **Phase 4** | **ESP32-CAM Firmware** | 1. Remove HC-SR04 driver from CAM build.<br/>2. Suppress all `Serial.print` logging from `camera.cpp` and `wifi.cpp` in production mode.<br/>3. Refactor `ai_client.cpp` to use clean `switch (class_id)` and dispatch `RESULT:BOTTLE`.<br/>4. Split `camera.cpp` (242 lines) into `camera_init.cpp` and `camera_capture.cpp`.<br/>5. Add automated `PING`/`PONG` heartbeat listener. |
| **Phase 5** | **Verification & Validation** | 1. Run unit tests in `ServerV3/test/`.<br/>2. Conduct hardware in-situ self-tests (Switch Conflict Test, Servo Jogging, HC-SR04 Timing).<br/>3. Run complete End-to-End sort cycle for Can, Glass, and Bottle. |
