#pragma once

#include <Arduino.h>

namespace ServoConfig
{
    constexpr uint8_t SERVO_1_PIN = 12;
    constexpr uint8_t SERVO_2_PIN = 13;

    constexpr uint32_t PWM_FREQUENCY = 50;
    constexpr uint8_t PWM_RESOLUTION = 16;

    // Continuous Rotation
    constexpr uint32_t STOP_PULSE_US = 1500;

    constexpr uint32_t FORWARD_PULSE_US = 1900;
    constexpr uint32_t REVERSE_PULSE_US = 1100;

    // Movement Sequence Timings
    constexpr unsigned long ROTATE_DURATION_MS = 5000;
    constexpr unsigned long STOP_DURATION_MS   = 3000;
}