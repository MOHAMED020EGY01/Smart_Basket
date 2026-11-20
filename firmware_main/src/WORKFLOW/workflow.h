#pragma once

#include <Arduino.h>

// =============================================================================
// firmware_main/src/WORKFLOW/workflow.h
// Clean, decoupled State Machine for ESP32-WROOM-32U Controller.
// =============================================================================

namespace Workflow
{
    enum class State : uint8_t
    {
        HOMING = 0,
        READY,
        CAPTURE,
        PROCESS,
        ACCEPTED,
        DOOR_OPENING,
        DOOR_WAIT_OPEN,
        DOOR_CLOSING,
        THANK_YOU,
        REJECT_DISPLAY,
        ERROR_DISPLAY,
        COOLDOWN,
        TEST
    };

    bool init();
    void update();
    State getState();
    void transitionTo(State newState);
    void triggerError(const char* code);
    bool enterTestMode();
    void exitTestMode();
}
