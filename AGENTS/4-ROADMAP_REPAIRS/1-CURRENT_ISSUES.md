# Current Issues & Root Cause Analysis

## 1. Problem Statement
The system previously suffered from perceived sensor lags, erratic HC-SR04 readings, and occasional missed camera capture triggers during sorting cycles.

---

## 2. Root Cause Breakdown

### A. Bidirectional UART Collisions (Primary Bottleneck)
* **What Happened:** While the WROOM was attempting to run its normal sorting cycle (detecting items, updating servos, triggering `CAPTURE`), the Web Dashboard / CAM was concurrently firing background polling requests (`TEST:SWITCHES`, `TEST:STATUS`) every 2.5 seconds over the shared UART line.
* **Impact:** 
  1. Frames collided on the single UART wire.
  2. WROOM stalled waiting for UART reply buffers to flush.
  3. Real user deposits were delayed or missed because the physical controller was answering switch queries.

### B. Blocking Sensor Read Routines
* **What Happened:** The original HC-SR04 driver utilized blocking `pulseIn()` with a 30,000µs timeout. When taking 5 samples, a failed or absorption event hung the CPU for up to 150ms.
* **Impact:** High jitter in the FSM update loop, preventing timely processing of incoming serial bytes.

### C. Immediate Transition Skipping "Scanning" Visuals
* **What Happened:** Upon sending `CAPTURE` to CAM, CAM captured a JPEG and returned `PROCESS` within 30-50ms. WROOM immediately updated the LCD to "Processing...", giving the user zero perceptual window to see "Scanning..." or hear the scan sound.

---

## 3. Required Transformation
The architecture must transition from a **bidirectional query-response polling bus** to a **pure forward event stream ("The Microbus Pattern")** in Normal Mode, reserving bidirectional communication strictly for explicit Test Mode.
