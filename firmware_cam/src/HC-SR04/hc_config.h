#pragma once

#include <Arduino.h>

// =============================================================================
// firmware_cam/src/HC-SR04/hc_config.h
//
// Pins per Workflow.md §5.1:
//   TRIG: GPIO13
//   ECHO: GPIO14 (Must be 3.3V level-shifted! 5V direct will damage ESP32)
// =============================================================================

namespace HCConfig
{
    constexpr uint8_t TRIG_PIN = 13;
    constexpr uint8_t ECHO_PIN = 14;
}
