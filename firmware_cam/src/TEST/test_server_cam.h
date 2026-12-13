#pragma once

#include <Arduino.h>

// =============================================================================
// firmware_cam/src/TEST/test_server_cam.h
//
// HTTP Test API server on ESP32-CAM (Port 80).
// Provides camera frame capture, HC-SR04 distance, AI inference, and UART ping
// endpoints per DOC/Test/Test_System.md §3 (CAM-side endpoints).
//
// Safety rules:
//   - Test mode blocks the production IDLE→DETECT trigger (HC disabled).
//   - Auto-exits after 5 minutes of inactivity.
//   - Camera buffer is always released before responding.
//   - pulseIn blocking for HC-SR04 is acceptable here (test context, short).
// =============================================================================

namespace TestServerCam
{
    // Initializes the HTTP test server and registers all routes.
    // Call once from setup() AFTER WiFi, Camera, and HC-SR04 are initialized.
    void init();

    // Call every iteration of loop() — services HTTP requests and the watchdog.
    void update();

    // Returns true if the CAM is currently in test mode (HC trigger suppressed).
    bool isInTestMode();

    // Controls the high-brightness onboard flash LED (GPIO 4)
    void triggerFlash(const char* action = "blink");
}
