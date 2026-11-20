#pragma once

// =============================================================================
// firmware_cam/src/CONFIG/secrets.example.h
//
// TEMPLATE — copy this file to secrets.h and fill in real values.
// secrets.h is git-ignored and must NEVER be committed.
// =============================================================================

namespace Secrets
{
    /// WiFi network SSID.
    constexpr const char* WIFI_SSID     = "YOUR_SSID_HERE";

    /// WiFi network password.
    constexpr const char* WIFI_PASSWORD = "YOUR_PASSWORD_HERE";

    /// FastAPI + YOLO server base URL (no trailing slash), e.g. "http://192.168.1.100:8000"
    constexpr const char* SERVER_URL    = "http://YOUR_SERVER_IP:8000";
}
