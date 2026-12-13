#pragma once

#include <Arduino.h>

namespace HCConfig
{
    constexpr float    DETECT_DISTANCE_CM = 50.0f;
    constexpr uint32_t STABILITY_MS       = 200;   // Rapid 200ms human presence debounce
    constexpr uint32_t ECHO_TIMEOUT_US    = 25000; // ~4.3m max distance timeout
    constexpr uint32_t POLL_INTERVAL_MS   = 35;    // High-cadence 35ms ultrasonic polling
}
