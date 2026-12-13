#pragma once

#include <Arduino.h>

// =============================================================================
// firmware_cam/src/WORKFLOW/workflow.h
//
// ESP32-CAM State Machine Controller.
// Non-blocking architecture using millis() timers.
//
// States:
//   BOOT -> IDLE -> DETECT -> CAPTURE -> UPLOAD -> REPORT -> WAIT_READY -> IDLE
// =============================================================================

namespace Workflow
{
    enum class State : uint8_t
    {
        BOOT,
        IDLE,
        DETECT,
        CAPTURE,
        UPLOAD,
        REPORT,
        WAIT_READY
    };

    // Initializes WiFi, Camera, HC-SR04, UARTLink.
    // Retries with backoff on failure; does not freeze forever.
    bool init();

    // Main non-blocking update loop. Call in loop().
    void update();

    // Returns current state
    State getState();
}
