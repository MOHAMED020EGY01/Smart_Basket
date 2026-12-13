#pragma once

#include "pins.h"

// =============================================================================
// firmware_main/src/CONFIG/switch_map.h
// Direct Limit Switch to ESP32 GPIO Mapping.
// =============================================================================

enum class SwitchId : uint8_t
{
    SERVO_CAN_OPEN = 0,
    SERVO_CAN_CLOSE,
    SERVO_GLASS_OPEN,
    SERVO_GLASS_CLOSE,
    SERVO_BOTTLE_OPEN,
    SERVO_BOTTLE_CLOSE,
    COUNT
};

namespace SwitchMap
{
    constexpr uint8_t PIN_SERVO_CAN_OPEN      = Pins::SWITCH_CAN_OPEN_PIN;
    constexpr uint8_t PIN_SERVO_CAN_CLOSE     = Pins::SWITCH_CAN_CLOSE_PIN;
    constexpr uint8_t PIN_SERVO_GLASS_OPEN    = Pins::SWITCH_GLASS_OPEN_PIN;
    constexpr uint8_t PIN_SERVO_GLASS_CLOSE   = Pins::SWITCH_GLASS_CLOSE_PIN;
    constexpr uint8_t PIN_SERVO_BOTTLE_OPEN   = Pins::SWITCH_BOTTLE_OPEN_PIN;
    constexpr uint8_t PIN_SERVO_BOTTLE_CLOSE  = Pins::SWITCH_BOTTLE_CLOSE_PIN;

    inline uint8_t getPin(SwitchId id)
    {
        switch (id)
        {
            case SwitchId::SERVO_CAN_OPEN:      return PIN_SERVO_CAN_OPEN;
            case SwitchId::SERVO_CAN_CLOSE:     return PIN_SERVO_CAN_CLOSE;
            case SwitchId::SERVO_GLASS_OPEN:    return PIN_SERVO_GLASS_OPEN;
            case SwitchId::SERVO_GLASS_CLOSE:   return PIN_SERVO_GLASS_CLOSE;
            case SwitchId::SERVO_BOTTLE_OPEN:   return PIN_SERVO_BOTTLE_OPEN;
            case SwitchId::SERVO_BOTTLE_CLOSE:  return PIN_SERVO_BOTTLE_CLOSE;
            default: return 0xFF;
        }
    }
}
