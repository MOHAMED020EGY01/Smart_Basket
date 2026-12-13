#pragma once

// =============================================================================
// firmware_main/src/CONFIG/secrets.example.h
//
// Template for hardware credentials and test security token on ESP32-WROOM.
// Copy this file to secrets.h and customize with your network settings.
// DO NOT commit secrets.h to source control!
// =============================================================================

namespace Secrets
{
    constexpr const char* WIFI_SSID      = "YOUR_WIFI_SSID";
    constexpr const char* WIFI_PASSWORD  = "YOUR_WIFI_PASSWORD";
    constexpr const char* TEST_API_TOKEN = "smartcart-test-token-change-me";

    // Fleet Dashboard server configuration
    constexpr const char* SERVER_URL     = "http://<PC_LAN_IP>:8000";
    constexpr const char* DEVICE_KEY     = "smartcart-fleet-device-key";
}
