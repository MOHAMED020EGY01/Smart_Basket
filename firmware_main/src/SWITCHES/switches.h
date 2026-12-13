#pragma once

#include <Arduino.h>
#include "../CONFIG/switch_map.h"

// =============================================================================
// firmware_main/src/SWITCHES/switches.h
//
// Direct GPIO Limit Switches with internal pull-ups and per-switch debounce.
// =============================================================================

namespace Switches
{
    // Initializes GPIO pins for direct limit switches (INPUT_PULLUP)
    void init();

    // Scans switch pins and updates debounced states.
    // Call in loop() periodically.
    void update();

    // Checks if a specific logical switch is currently pressed (debounced).
    bool isPressed(SwitchId id);

    // Safety check: returns true if both OPEN and CLOSE switches of the same door
    // are pressed at the same time (physical switch fault / wiring fault).
    bool hasSwitchFault(SwitchId openId, SwitchId closeId);

    // Returns packed bitmask of debounced switch states (for diagnostics)
    uint8_t getRawState();
}
