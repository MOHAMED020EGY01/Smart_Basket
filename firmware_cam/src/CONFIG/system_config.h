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
    constexpr float    AI_CONFIDENCE_THRESHOLD = 0.70f;

    // ── WAIT_READY timeout ────────────────────────────────────────────────────
    /// If READY is not received from WROOM within this time, reset to IDLE.
    constexpr uint32_t WAIT_READY_TIMEOUT_MS   = 30000;

    // ── WiFi ──────────────────────────────────────────────────────────────────
    /// Max time to wait for a single WiFi connect attempt.
    constexpr uint32_t WIFI_CONNECT_TIMEOUT_MS = 15000;

    /// Delay between connection retries (boot-time, may use delay()).
    constexpr uint32_t WIFI_RETRY_DELAY_MS     = 500;

    /// Backoff cap for successive boot retries.
    constexpr uint8_t  WIFI_MAX_RETRIES        = 5;
}
