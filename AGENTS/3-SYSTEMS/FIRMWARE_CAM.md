# Firmware CAM (ESP32-CAM AI-Thinker)

Located at `firmware_cam/`. Compiles under environment `[env:esp32cam]`.

## Key Modules
* **`CAMERA/camera.cpp`**: OV2640 initialization, configuration, JPEG frame capture and memory release (`esp_camera_fb_return`).
* **`WIFI/wifi.cpp`**: Non-blocking Wi-Fi station connection manager with automatic exponential backoff reconnection.
* **`AI/ai_client.cpp`**: HTTP client that sends multipart JPEG frames to FastAPI `/scan` and parses classification JSON. Also sends periodic heartbeat sync packets to `/api/baskets/sync`.
* **`UART/uart_link.cpp`**: Primary communication bridge over `Serial` (UART0) on GPIO 3 (RX) and GPIO 1 (TX).
  * **Critical:** All `Serial.printf` debug prints are forbidden in production code as they corrupt the WROOM UART bus.
* **`TEST/test_server_cam.cpp`**: Built-in HTTP server listening on port 80. Proxies web test requests (`/test/distance`, `/test/switches`, `/test/servo`, etc.) into UART `TEST:*` commands to WROOM.
