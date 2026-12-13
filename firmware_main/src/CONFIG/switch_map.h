#pragma once

#include "pins.h"

// =============================================================================
// firmware_main/src/CONFIG/switch_map.h
// Direct Limit Switch to ESP32 GPIO Mapping.
// =============================================================================

enum class SwitchId : uint8_t
{
    SERVO_DOOR1_OPEN = 0,
    SERVO_DOOR1_CLOSE,
    SERVO_DOOR2_OPEN,
    SERVO_DOOR2_CLOSE,
    SERVO_DOOR3_OPEN,
    SERVO_DOOR3_CLOSE,
    COUNT
};

namespace SwitchMap
{
    constexpr uint8_t PIN_SERVO_DOOR1_OPEN      = Pins::SWITCH_DOOR1_OPEN_PIN;
    constexpr uint8_t PIN_SERVO_DOOR1_CLOSE     = Pins::SWITCH_DOOR1_CLOSE_PIN;
    constexpr uint8_t PIN_SERVO_DOOR2_OPEN      = Pins::SWITCH_DOOR2_OPEN_PIN;
    constexpr uint8_t PIN_SERVO_DOOR2_CLOSE     = Pins::SWITCH_DOOR2_CLOSE_PIN;
    constexpr uint8_t PIN_SERVO_DOOR3_OPEN      = Pins::SWITCH_DOOR3_OPEN_PIN;
    constexpr uint8_t PIN_SERVO_DOOR3_CLOSE     = Pins::SWITCH_DOOR3_CLOSE_PIN;

    inline uint8_t getPin(SwitchId id)
    {
        switch (id)
        {
            case SwitchId::SERVO_DOOR1_OPEN:      return PIN_SERVO_DOOR1_OPEN;
            case SwitchId::SERVO_DOOR1_CLOSE:     return PIN_SERVO_DOOR1_CLOSE;
            case SwitchId::SERVO_DOOR2_OPEN:      return PIN_SERVO_DOOR2_OPEN;
            case SwitchId::SERVO_DOOR2_CLOSE:     return PIN_SERVO_DOOR2_CLOSE;
            case SwitchId::SERVO_DOOR3_OPEN:      return PIN_SERVO_DOOR3_OPEN;
            case SwitchId::SERVO_DOOR3_CLOSE:     return PIN_SERVO_DOOR3_CLOSE;
            default: return 0xFF;
        }
    }
}
