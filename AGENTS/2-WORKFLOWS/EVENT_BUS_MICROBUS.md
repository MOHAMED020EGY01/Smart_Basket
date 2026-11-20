# Telemetry Piggybacking Architecture ("The Microbus Pattern")

To eliminate UART collisions and round-trip polling latency, the system uses the **Microbus Pattern**:
All physical state changes on WROOM piggyback on the natural forward messages flowing towards the CAM and Server.

```
+─────────────────────────────────────────────────────────────+
|               The Forward-Only Microbus Stream               |
|                                                             |
|   WROOM (Sensors) ──────► CAM (Gateway) ──────► Server / UI |
+─────────────────────────────────────────────────────────────+
```

## How It Works:
Instead of sending bare commands like `CAPTURE\n` or `READY\n`, WROOM attaches a telemetry payload to every forward event:

```json
EVENT:CAPTURE:{"st":"CAPTURE","dist":23.4,"sw":{"co":0,"cc":1,"go":0,"gc":1,"bo":0,"bc":1}}
EVENT:BUSY:{"st":"CAN_OPENING","dist":-1.0,"sw":{"co":0,"cc":0,"go":0,"gc":1,"bo":0,"bc":1}}
EVENT:READY:{"st":"READY","dist":-1.0,"sw":{"co":0,"cc":1,"go":0,"gc":1,"bo":0,"bc":1}}
EVENT:ERROR:{"st":"DOOR_TIMEOUT","dist":-1.0,"sw":{"co":0,"cc":0,"go":0,"gc":1,"bo":0,"bc":1}}
```

## Benefits:
1. **Zero Bus Contention:** CAM never sends queries backwards while WROOM is executing normal sorting cycles.
2. **Instant UI Updates:** The Web Dashboard receives switch transitions and live distance data naturally as part of regular operation.
3. **Deterministic Timings:** FreeRTOS tasks run smoothly without unexpected UART read interrupts during actuator moves.
