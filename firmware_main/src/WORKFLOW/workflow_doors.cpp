#include "workflow_doors.h"
#include "../CONFIG/timing_config.h"
#include "../LCD/lcd.h"
#include "../MP3/mp3.h"
#include "../UART/uart_link.h"
#include "../HC-SR04/hc.h"

namespace Workflow
{
    void setupDoorSwitches(DoorId door, DoorContext& ctx)
    {
        ctx.activeDoor = door;
        switch (door)
        {
            case DoorId::DOOR1:
                ctx.activeOpenSwitch  = SwitchId::SERVO_DOOR1_OPEN;
                ctx.activeCloseSwitch = SwitchId::SERVO_DOOR1_CLOSE;
                break;
            case DoorId::DOOR2:
                ctx.activeOpenSwitch  = SwitchId::SERVO_DOOR2_OPEN;
                ctx.activeCloseSwitch = SwitchId::SERVO_DOOR2_CLOSE;
                break;
            case DoorId::DOOR3:
                ctx.activeOpenSwitch  = SwitchId::SERVO_DOOR3_OPEN;
                ctx.activeCloseSwitch = SwitchId::SERVO_DOOR3_CLOSE;
                break;
            default: break;
        }
    }

    void handleDoorHoming(uint8_t& homingIndex, unsigned long entryTime, DoorContext& ctx)
    {
        const unsigned long elapsed = millis() - entryTime;
        if (homingIndex >= static_cast<uint8_t>(DoorId::COUNT))
        {
            ServoModule::stopAll();
            LCD::showReady();
            UARTLink::sendReady();
            HCModule::enable();
            transitionTo(State::READY);
            return;
        }

        const DoorId door = static_cast<DoorId>(homingIndex);
        setupDoorSwitches(door, ctx);

        if (Switches::hasSwitchFault(ctx.activeOpenSwitch, ctx.activeCloseSwitch))
        {
            triggerError("SWITCH_FAULT");
            return;
        }

        if (Switches::isPressed(ctx.activeCloseSwitch))
        {
            ServoModule::stop(door);
            homingIndex++;
            transitionTo(State::HOMING);
            return;
        }

        ServoModule::close(door);
        if (elapsed >= TimingConfig::HOMING_TIMEOUT_MS)
        {
            ServoModule::stop(door);
            triggerError("HOMING_FAIL");
        }
    }

    void handleDoorOpening(unsigned long elapsed, const DoorContext& ctx)
    {
        if (Switches::isPressed(ctx.activeOpenSwitch))
        {
            ServoModule::stop(ctx.activeDoor);
            transitionTo(State::DOOR_WAIT_OPEN);
        }
        else if (elapsed >= TimingConfig::SERVO_TIMEOUT_MS)
        {
            triggerError("DOOR_TIMEOUT");
        }
    }

    void handleDoorClosing(unsigned long elapsed, const DoorContext& ctx)
    {
        if (Switches::isPressed(ctx.activeCloseSwitch))
        {
            ServoModule::stop(ctx.activeDoor);
            LCD::showThanks();
            MP3Module::playThanks();
            transitionTo(State::THANK_YOU);
        }
        else if (elapsed >= TimingConfig::SERVO_TIMEOUT_MS)
        {
            triggerError("DOOR_TIMEOUT");
        }
    }
}
