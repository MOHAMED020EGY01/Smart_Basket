#pragma once

#include <Arduino.h>
#include "../../AI/src/ai_client.h"

// =====================================================
// Workflow State Machine Definition
// =====================================================

enum class SystemState
{
    READY,
    SCAN,
    PROCESS,
    SERVO_1_FORWARD,
    SERVO_1_PAUSE,
    SERVO_1_REVERSE,
    SERVO_2_MOVE,
    SERVO_2_PAUSE,
    SERVO_2_REVERSE,
    REJECT_DISPLAY,
    ERROR_DISPLAY
};

namespace Workflow
{
    // Initializes workflow state machine
    void init();

    // Runs one non-blocking tick of the state machine
    void update();

    // Retrieves the current state
    SystemState getState();
}
