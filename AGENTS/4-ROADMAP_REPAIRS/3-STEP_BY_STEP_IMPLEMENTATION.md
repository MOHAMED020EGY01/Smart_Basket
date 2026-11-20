# Step-by-Step Implementation Guide

This guide details the exact code modifications required across each component of the stack.

---

## Step 1: WROOM Firmware (`firmware_main`)

### 1.1 Non-Blocking Hardware Interrupt for HC-SR04
* **File:** `src/HC-SR04/hc.cpp`
* **Action:** Attach interrupt on `Pins::HC_ECHO_PIN` (GPIO 15) for `CHANGE`.
* **Details:** Record microsecond deltas between `RISING` and `FALLING`. Filter noise (< 150µs or > 25,000µs) and enforce a 35ms watchdog.

### 1.2 Microbus Serialization in UART Link
* **File:** `src/UART/uart_link.cpp` & `shared/uart_protocol.h`
* **Action:** Add helper `sendEvent(const char* eventType, const char* jsonPayload)`.
* **Format:** Send `EVENT:<TYPE>:<JSON>\n` on `CamSerial` (UART2).

### 1.3 State Machine Telemetry Piggybacking
* **File:** `src/WORKFLOW/workflow.cpp`
* **Action:**
  * In `State::READY`, upon `wasTriggered()`, snapshot all 6 switches and the trigger distance, bundle into JSON, and dispatch via `sendEvent("CAPTURE", payload)`.
  * Maintain LCD "Scanning..." message for a minimum threshold of 700ms before honoring incoming `PROCESS` from CAM.
  * In `State::COOLDOWN` -> `State::READY`, dispatch `sendEvent("READY", payload)` carrying end-of-cycle switch verification.

---

## Step 2: CAM Firmware (`firmware_cam`)

### 2.1 Microbus Ingestion & Relay
* **File:** `src/UART/uart_link.cpp`
* **Action:** Parse `EVENT:<TYPE>:<PAYLOAD>`. Extract the JSON payload and post it asynchronously to FastAPI or store it in memory for the next server sync.

### 2.2 Suppress Normal Mode Queries
* **File:** `src/TEST/test_server_cam.cpp`
* **Action:**
  * Reject any incoming HTTP diagnostic requests (e.g., `/test/distance`, `/test/switches`) with HTTP 403 / "Locked: System is in Normal Mode" unless `inTestMode == true`.
  * Guarantee zero `Serial.printf` debug logs in production code.

---

## Step 3: FastAPI Backend (`ServerV3`)

### 3.1 Live State Cache
* **File:** `app/core/routes.py` & `app/fleet/`
* **Action:** Store the latest switches snapshot and distance received from CAM multipart scan headers or periodic sync.
* **Benefit:** When the Web UI requests current status, FastAPI serves the cached live state instantly without querying the microcontrollers.

### 3.2 Test Mode Interlocks
* **File:** `app/test_system/router.py`
* **Action:** Enforce that test endpoints verify `test_mode_active` state prior to forwarding commands to CAM.

---

## Step 4: React Web Dashboard (`ServerV3/web`)

### 4.1 Eliminate Background Polling
* **File:** `src/components/DiagnosticTab.tsx`
* **Action:** Remove the `setInterval(pollSwitches, 2500)` loop during Normal Mode. Switch status updates dynamically from live scan responses or WebSocket/SSE events.

### 4.2 Strict Test Mode Guard
* **File:** `src/components/DiagnosticTab.tsx`
* **Action:**
  * Keep all actuator buttons disabled until the user explicitly toggles "Enter Test Mode".
  * Display a prominent amber banner explaining that sorting is paused for diagnostic bench tests.
