# Proposed Fix Architecture: The Microbus Protocol

## Core Concept
In **Normal Basket Mode**, telemetry rides forward on the natural sorting sequence ("The Microbus"). Reverse queries from CAM to WROOM are completely forbidden.

```
+─────────────────────────────────────────────────────────────+
|               Normal Mode: Forward Microbus                 |
|                                                             |
|   WROOM (Sensors) ──────► CAM (Gateway) ──────► Server / UI |
|                                                             |
|   - Piggybacks switches & distance with every CAPTURE       |
|   - Piggybacks door transitions with every READY            |
|   - ZERO reverse polling queries over UART                  |
+─────────────────────────────────────────────────────────────+
                               │
               User clicks "Enter Test Mode"
                               │
                               ▼
+─────────────────────────────────────────────────────────────+
|            Test Mode: Point-to-Point Sandbox                |
|                                                             |
|   WROOM (FSM Paused) ◄────► CAM (Proxy) ◄─────► Server / UI |
|                                                             |
|   - Normal sorting paused                                   |
|   - Free point-to-point command/response testing            |
+─────────────────────────────────────────────────────────────+
```

---

## The Microbus Message Format
Instead of bare text tokens, forward lifecycle events carry structured state payloads:

### 1. Item Deposit Trigger:
`EVENT:CAPTURE:{"switches":{"c_o":false,"c_c":true,"g_o":false,"g_c":true,"b_o":false,"b_c":true},"dist_cm":18.5,"state":"CAPTURE"}`

### 2. Door Motion Transition:
`EVENT:DOOR:{"door":"can","action":"opened","switches":{"c_o":true,"c_c":false}}`

### 3. Cycle Completion:
`EVENT:READY:{"switches":{"c_o":false,"c_c":true,"g_o":false,"g_c":true,"b_o":false,"b_c":true},"state":"READY"}`

---

## Architectural Guarantees
1. **Zero Collision Guarantee:** Normal mode UART traffic only flows in one direction (WROOM -> CAM).
2. **Real-time Live Telemetry:** Dashboard displays live switch state and camera vision without issuing any background HTTP or UART polling queries.
3. **Hardware Determinism:** FreeRTOS and FSM loops execute without serial blocking pauses.
