#pragma once

#include <Arduino.h>
#include "../../SERVO/src/servo_config.h"

// =====================================================
// Workflow Timing Configuration (Non-blocking)
// =====================================================

namespace WorkflowConfig
{
    // Servo 1: Forward 5s -> Stop 3s -> Reverse 5s -> Stop
    constexpr unsigned long SERVO1_FORWARD_MS = ServoConfig::ROTATE_DURATION_MS; // 5000ms
    constexpr unsigned long SERVO1_PAUSE_MS   = ServoConfig::STOP_DURATION_MS;   // 3000ms
    constexpr unsigned long SERVO1_REVERSE_MS = ServoConfig::ROTATE_DURATION_MS; // 5000ms

    // Servo 2: Forward 5s -> Stop 3s -> Reverse 5s -> Stop
    constexpr unsigned long SERVO2_MOVE_MS    = ServoConfig::ROTATE_DURATION_MS; // 5000ms
    constexpr unsigned long SERVO2_PAUSE_MS   = ServoConfig::STOP_DURATION_MS;   // 3000ms
    constexpr unsigned long SERVO2_REVERSE_MS = ServoConfig::ROTATE_DURATION_MS; // 5000ms
}

