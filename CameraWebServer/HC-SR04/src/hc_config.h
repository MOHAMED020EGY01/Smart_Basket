#pragma once

#include <Arduino.h>

namespace HCConfig
{
    // =================================================
    // Mode
    // =================================================

    // true  = Use development button
    // false = Use HC-SR04
    constexpr bool DEVELOPMENT_MODE = false;


    // =================================================
    // HC-SR04 Pins
    // =================================================

    constexpr uint8_t TRIG_PIN = 2;
    constexpr uint8_t ECHO_PIN = 3;


    // =================================================
    // Detection
    // =================================================

    constexpr float DETECTION_DISTANCE_CM = 50.0f;


    // =================================================
    // Development Button
    // =================================================

    constexpr uint8_t BUTTON_PIN = 2;


    // =================================================
    // Measurement
    // =================================================

    constexpr unsigned long ECHO_TIMEOUT_US = 30000UL;


    // =================================================
    // Button Debounce
    // =================================================

    constexpr unsigned long BUTTON_DEBOUNCE_MS = 50;
}