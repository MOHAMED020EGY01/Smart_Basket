#pragma once

// =============================================================================
// firmware_cam/src/CONFIG/system_config.h
//
// Global, non-secret configuration for the ESP32-CAM firmware.
// Hardware credentials (WiFi SSID/password, server URL) live in secrets.h.
// =============================================================================

#include <Arduino.h>

namespace SystemConfig
{
    // ── Serial ───────────────────────────────────────────────────────────────
    // UART0 is the UART link to the WROOM. No Serial prints in runtime code.
    // Serial.begin() is NOT called; CORE_DEBUG_LEVEL=0 silences ESP-IDF output.
    constexpr uint32_t UART_BAUD = 115200;

    // ── HC-SR04 trigger ───────────────────────────────────────────────────────
    /// Distance threshold: object must be closer than this to trigger.
    constexpr float    HC_DETECT_DISTANCE_CM   = 50.0f;

    /// Object must remain inside the threshold for this long before capture.
    constexpr uint32_t HC_STABILITY_MS         = 1000;

    /// pulseIn timeout to avoid blocking forever on a bad echo.
    constexpr uint32_t HC_ECHO_TIMEOUT_US      = 30000;

    // ── AI server ─────────────────────────────────────────────────────────────
    /// Server endpoint path (host + port come from secrets.h).
    constexpr const char* AI_ENDPOINT          = "/scan";

    /// Per-attempt HTTP timeout (ms).
    constexpr uint32_t AI_HTTP_TIMEOUT_MS      = 6000;

    /// Number of upload attempts before giving up.
    constexpr uint8_t  AI_RETRY_COUNT          = 2;

    /// Minimum confidence to accept a classification; below this → REJECT.
    constexpr float    AI_CONFIDENCE_THRESHOLD = 0.50f;

    // ── WAIT_READY timeout ────────────────────────────────────────────────────
    /// If READY is not received from WROOM within this time, reset to IDLE.
    constexpr uint32_t WAIT_READY_TIMEOUT_MS   = 30000;

    // ── WiFi ──────────────────────────────────────────────────────────────────
    /// Max time to wait for a single WiFi connect attempt.
    constexpr uint32_t WIFI_CONNECT_TIMEOUT_MS = 10000;

    /// Delay between connection retries (boot-time, may use delay()).
    constexpr uint32_t WIFI_RETRY_DELAY_MS     = 500;

    /// Backoff cap for successive boot retries.
    constexpr uint8_t  WIFI_MAX_RETRIES        = 2;

    // ── SoftAP Provisioning Portal ────────────────────────────────────────────
    /// AP SSID broadcast when provisioning portal is active.
    constexpr const char* AP_SSID              = "SmartBasket-Setup";

    /// AP password (open network when empty string; min 8 chars if set).
    constexpr const char* AP_PASSWORD          = "12345678";

    /// HTTP port for the captive portal web server.
    /// NOTE: Port 80. The portal only runs while the STA is down, so it never
    /// overlaps the STA-only TestServerCam (which binds 80 only when connected).
    /// Users open http://192.168.4.1/.
    constexpr uint16_t    AP_HTTP_PORT         = 8080;

    /// AP stays active for this duration if no credentials are submitted (ms).
    /// After timeout, AP is stopped and normal reconnect resumes.
    constexpr uint32_t    AP_PORTAL_TIMEOUT_MS = 120000;   // 2 minutes

    /// Maximum time to wait while joining the user-supplied Wi-Fi during a
    /// "test connection" probe (ms). Short to limit shared-radio disruption.
    constexpr uint32_t    AP_TEST_JOIN_TIMEOUT_MS = 5000;

    /// HTTP timeout for the server health-check probe (GET <server>/health).
    constexpr uint32_t    AP_TEST_HTTP_TIMEOUT_MS = 4000;

    // ── NVS Namespace ─────────────────────────────────────────────────────────
    /// Preferences namespace for persisted Wi-Fi credentials.
    constexpr const char* NVS_NAMESPACE        = "wifi_cfg";
    constexpr const char* NVS_KEY_SSID         = "ssid";
    constexpr const char* NVS_KEY_PASS         = "password";
    constexpr const char* NVS_KEY_SERVER       = "server_url";

    // ── FreeRTOS Tasks ────────────────────────────────────────────────────────
    /// Stack size (bytes) for the Core 0 network/provisioning task.
    constexpr uint32_t    NET_TASK_STACK       = 12288;

    /// Stack size (bytes) for the Core 1 vision/UART task.
    constexpr uint32_t    VISION_TASK_STACK    = 8192;
}
