#pragma once

#include <Arduino.h>

// =============================================================================
// firmware_main/src/CONFIG/timing_config.h
//
// System and hardware timing configurations for ESP32-WROOM.
// =============================================================================

namespace TimingConfig
{
    // ── UART & Serial ────────────────────────────────────────────────────────
    constexpr uint32_t UART_LINK_BAUD        = 115200;
    constexpr uint32_t DEBUG_SERIAL_BAUD     = 115200;
    constexpr uint32_t MP3_SERIAL_BAUD       = 9600;

    // ── Door Cycle & Servo Timers ────────────────────────────────────────────
    constexpr uint32_t DOOR_WAIT_OPEN_MS      = 2000;  // Time door stays open
    constexpr uint32_t SERVO_TIMEOUT_MS       = 5000;  // Per-direction limit switch timeout
    constexpr uint32_t HOMING_TIMEOUT_MS      = 5000;  // Max duration allowed to reach CLOSE switch at boot
    constexpr uint32_t COOLDOWN_MS            = 3000;  // Post-cycle cooldown before sending READY
    constexpr uint32_t ERROR_DISPLAY_MS       = 2500;  // Duration to show error before cooldown
    constexpr uint32_t REJECT_DISPLAY_MS      = 2000;  // Duration to show reject before cooldown
    constexpr uint32_t THANKS_DISPLAY_MS      = 2000;  // Duration to show thank you before cooldown
    constexpr uint32_t PROCESS_UART_TIMEOUT_MS= 15000; // Timeout waiting for CAM result during PROCESS
    constexpr uint32_t RESULT_HOLD_MS         =  1200; // Extra display time (1.2s) after result received before acting

    // ── Servo LEDC PWM Signals (Continuous Rotation) ─────────────────────────
    constexpr uint32_t PWM_FREQUENCY_HZ      = 50;
    constexpr uint8_t  PWM_RESOLUTION_BITS   = 16;
    constexpr uint32_t SERVO_STOP_PULSE_US   = 1500;
    constexpr uint32_t SERVO_OPEN_PULSE_US   = 1100;
    constexpr uint32_t SERVO_CLOSE_PULSE_US  = 1900;

    // ── Switch Debounce (Direct GPIO) ────────────────────────────────────────
    constexpr uint32_t SWITCH_DEBOUNCE_MS    = 15;
}
