#pragma once

#include <Arduino.h>

// =====================================================
// AI Client Configuration
// =====================================================

namespace AIConfig
{
    // IP and Port of the external FastAPI Python Server running YOLO11
    constexpr const char* SERVER_HOST = "192.168.137.1";
    constexpr uint16_t SERVER_PORT = 8000;
    constexpr const char* SCAN_ENDPOINT = "/scan";

    // Network Request Timeout
    constexpr uint32_t HTTP_TIMEOUT_MS = 12000;
}
