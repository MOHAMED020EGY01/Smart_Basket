#pragma once

#include <Arduino.h>

// =============================================================================
// firmware_main/src/SERVO/servo.h
// Continuous rotation servo controller for 3 doors using ESP32 LEDC PWM.
// =============================================================================

enum class DoorId : uint8_t
{
    DOOR1 = 0,
    DOOR2,
    DOOR3,
    COUNT
};

namespace ServoModule
{
    bool init();
    void open(DoorId door);
    void close(DoorId door);
    void stop(DoorId door);
    void stopAll();
}
