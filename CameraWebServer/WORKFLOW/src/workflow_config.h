#pragma once

#include <Arduino.h>

// =====================================================
// Workflow Timing Configuration (Non-blocking)
// =====================================================

namespace WorkflowConfig
{
    // Servo 1: Forward 0.9s -> Stop 1.0s -> Reverse 0.9s -> Stop
    constexpr unsigned long SERVO1_FORWARD_MS = 900;
    constexpr unsigned long SERVO1_PAUSE_MS   = 1000;
    constexpr unsigned long SERVO1_REVERSE_MS = 900;

    // Servo 2: Move 1.0s -> Stop 0.8s -> Reverse 1.0s -> Stop
    constexpr unsigned long SERVO2_MOVE_MS    = 1000;
    constexpr unsigned long SERVO2_PAUSE_MS   = 800;
    constexpr unsigned long SERVO2_REVERSE_MS = 1000;
}
