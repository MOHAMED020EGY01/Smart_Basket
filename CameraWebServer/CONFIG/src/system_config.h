#pragma once

#include <Arduino.h>
#include <IPAddress.h>

// =====================================================
// Global System Configuration
// =====================================================

namespace SystemConfig
{
    // Serial Baudrate
    constexpr uint32_t SERIAL_BAUDRATE = 115200;
    constexpr uint32_t SERIAL_BOOT_DELAY_MS = 2000;

    // Fast Path Timers & Delays
    constexpr unsigned long SCAN_DISPLAY_MS = 600;
    constexpr unsigned long REJECT_DISPLAY_MS = 2000;
    constexpr unsigned long ERROR_DISPLAY_MS = 2500;
}
