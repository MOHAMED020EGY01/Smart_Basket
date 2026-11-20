# Network Topology & API Proxy

```
[ Web Browser / Dashboard ]
             │
             │ HTTP (Port 8000)
             ▼
┌───────────────────────────────────────────────┐
│              FastAPI ServerV3                 │
│  - /api/baskets (Fleet management)            │
│  - /api/test/mode/{enter|exit}                │
│  - /api/test/run/{test_name}                  │
│  - /scan (YOLO inference endpoint)            │
└──────────────────────┬────────────────────────┘
                       │
                       │ HTTP / Wi-Fi (2.4 GHz)
                       ▼
┌───────────────────────────────────────────────┐
│               ESP32-CAM (Eye)                 │
│  IP: 192.168.137.136 (or smartcart-cam.local) │
│  - HTTP Client -> POST /scan (Upload images)  │
│  - HTTP Server (:80) -> Transparent Test Proxy│
└──────────────────────┬────────────────────────┘
                       │
                       │ 3.3V Hardware UART (115200 8N1)
                       ▼
┌───────────────────────────────────────────────┐
│              ESP32-WROOM (Body)               │
│  Air-gapped (No IP, No Wi-Fi)                 │
│  Executes physical sorting & sensor reads     │
└───────────────────────────────────────────────┘
```

### Critical Communication Rules:
1. CAM is the sole network endpoint. WROOM never directly connects to any TCP/IP stack.
2. In Normal Mode, Server never polls WROOM.
3. In Test Mode, Server routes diagnostic calls to CAM, which proxies them as `TEST:<CMD>` over UART.
