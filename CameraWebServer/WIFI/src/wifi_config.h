#pragma once

#include <IPAddress.h>

// =====================================================
// Wi-Fi Configuration
// =====================================================

namespace WiFiConfig
{
    constexpr const char* SSID =
        "0205";

    constexpr const char* PASSWORD =
        "12345678";

    constexpr uint32_t CONNECT_TIMEOUT_MS =
        15000;

    constexpr uint32_t RETRY_DELAY_MS =
        500;

    // -------------------------------------------------
    // Static IP Configuration
    // -------------------------------------------------
    constexpr bool USE_STATIC_IP = true;

    // ESP32-CAM Static IP
    const IPAddress LOCAL_IP(192, 168, 137, 202);

    // Network Gateway (e.g. Hotspot or Router IP)
    const IPAddress GATEWAY(192, 168, 137, 1);

    // Subnet Mask
    const IPAddress SUBNET(255, 255, 255, 0);

    // Primary & Secondary DNS
    const IPAddress PRIMARY_DNS(192, 168, 137, 1);
    const IPAddress SECONDARY_DNS(8, 8, 8, 8);
}