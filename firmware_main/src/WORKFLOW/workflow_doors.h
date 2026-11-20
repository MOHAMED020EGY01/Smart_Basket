#pragma once

#include "workflow.h"
#include "../SERVO/servo.h"
#include "../SWITCHES/switches.h"

namespace Workflow
{
    struct DoorContext
    {
        DoorId activeDoor;
        SwitchId activeOpenSwitch;
        SwitchId activeCloseSwitch;
    };

    void setupDoorSwitches(DoorId door, DoorContext& ctx);
    void handleDoorHoming(uint8_t& homingIndex, unsigned long entryTime, DoorContext& ctx);
    void handleDoorOpening(unsigned long elapsed, const DoorContext& ctx);
    void handleDoorClosing(unsigned long elapsed, const DoorContext& ctx);
}
