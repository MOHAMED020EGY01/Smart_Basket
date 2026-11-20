# AGENTS Knowledge Base Index

This directory serves as the modular technical reference for AI agents working on the **Smart Cart AI Recycling System** (CameraWebServer project).

---

## 📁 Directory Structure

```
AGENTS/
├── 0-INDEX.md                   <-- You are here
├── 1-ARCHITECTURE/
│   ├── OVERVIEW.md              # System roles, air-gap concept, and hardware split
│   ├── HARDWARE_PINS.md         # Exact pinout definitions for WROOM & CAM
│   └── NETWORK_TOPOLOGY.md      # Wi-Fi gateway, HTTP proxy, and FastAPI routing
├── 2-WORKFLOWS/
│   ├── NORMAL_BASKET_CYCLE.md   # Step-by-step normal sorting sequence
│   ├── TEST_DIAGNOSTIC_MODE.md  # Exclusive diagnostic sandbox rules
│   └── EVENT_BUS_MICROBUS.md    # Single-direction telemetry piggybacking protocol
├── 3-SYSTEMS/
│   ├── FIRMWARE_MAIN_WROOM.md   # WROOM FSM, actuators, and interrupt sensor logic
│   ├── FIRMWARE_CAM.md          # ESP32-CAM optical capture & proxy server
│   ├── SERVERV3_FASTAPI_AI.md   # FastAPI backend, YOLO segmentation, Fleet SQLite
│   └── WEB_DASHBOARD.md         # React/Vite responsive management & diagnostics UI
├── 4-ROADMAP_REPAIRS/
│   ├── 1-CURRENT_ISSUES.md      # Root cause analysis of UART conflicts & blocking loops
│   ├── 2-PROPOSED_FIX_ARCHITECTURE.md # Forward-only Microbus telemetry design
│   └── 3-STEP_BY_STEP_IMPLEMENTATION.md # Exact code implementation tasks per layer
└── 5-PROBLEMS/                    # Known hardware & firmware bug investigations
    ├── 00-INDEX.md              # Problems index & status ledger
    └── 01-PROCESS_FREEZE_RACE_CONDITION.md # The 700ms Process screen hang root cause
```

---

## 🧭 Quick Links

* Read the primary entry document: [`/AGENTS.md`](../AGENTS.md)
* Physical pin allocations: [`1-ARCHITECTURE/HARDWARE_PINS.md`](1-ARCHITECTURE/HARDWARE_PINS.md)
* Normal recycling lifecycle: [`2-WORKFLOWS/NORMAL_BASKET_CYCLE.md`](2-WORKFLOWS/NORMAL_BASKET_CYCLE.md)
* Piggyback telemetry ("Microbus"): [`2-WORKFLOWS/EVENT_BUS_MICROBUS.md`](2-WORKFLOWS/EVENT_BUS_MICROBUS.md)
* Test Mode specifications: [`2-WORKFLOWS/TEST_DIAGNOSTIC_MODE.md`](2-WORKFLOWS/TEST_DIAGNOSTIC_MODE.md)
