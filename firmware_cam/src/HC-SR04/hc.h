#pragma once

#include <Arduino.h>

// =============================================================================
// firmware_cam/src/HC-SR04/hc.h
//
// HC-SR04 Ultrasonic Sensor driver with 1.0 s stability filter.
// Triggers ONLY when an object is detected closer than threshold
// continuously for 1.0 second.
// =============================================================================

namespace HCModule
{
    bool init();

    // Enables/disables trigger processing (disabled during capture/processing)
    void enable();
    void disable();

    // Returns true when the 1.0 s continuous stability condition is met.
    // Automatically resets trigger after returning true once.
    bool wasTriggered();

    // Immediate distance reading in cm (-1.0f on timeout or invalid)
    float readDistanceCm();
}
