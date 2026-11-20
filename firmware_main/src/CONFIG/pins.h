#pragma once

#include <Arduino.h>

// =============================================================================
// firmware_main/src/CONFIG/pins.h
// Hardware Pin Mapping for ESP32-WROOM-32U (38-pin).
// =============================================================================

namespace Pins
{
    // ── HC-SR04 Ultrasonic Sensor (Direct to WROOM) ──────────────────────────
    constexpr uint8_t HC_TRIG_PIN            = 5;  // GPIO5 (Output 3.3V)
    constexpr uint8_t HC_ECHO_PIN            = 15; // GPIO15 (Input via Divider)

    // ── UART Link (to ESP32-CAM UART0) ────────────────────────────────────────
    constexpr int UART_CAM_RX                = 16; // GPIO16 (RX2)
    constexpr int UART_CAM_TX                = 17; // GPIO17 (TX2)

    // ── Servos (LEDC PWM output -> 3.3V to 5V Level Converter) ───────────────
    constexpr uint8_t SERVO_CAN_PIN          = 25; // Servo 1 (CAN)
    constexpr uint8_t SERVO_GLASS_PIN        = 26; // Servo 2 (GLASS)
    constexpr uint8_t SERVO_BOTTLE_PIN       = 27; // Servo 3 (BOTTLE)

    // ── Limit Switches (Direct GPIO, internal pull-up, switch to GND) ────────
    constexpr uint8_t SWITCH_CAN_OPEN_PIN    = 18; // GPIO18
    constexpr uint8_t SWITCH_CAN_CLOSE_PIN   = 19; // GPIO19
    constexpr uint8_t SWITCH_GLASS_OPEN_PIN  = 23; // GPIO23
    constexpr uint8_t SWITCH_GLASS_CLOSE_PIN = 4;  // GPIO4
    constexpr uint8_t SWITCH_BOTTLE_OPEN_PIN = 13; // GPIO13
    constexpr uint8_t SWITCH_BOTTLE_CLOSE_PIN= 14; // GPIO14

    // ── I2C LCD (16x2, PCF8574) ──────────────────────────────────────────────
    constexpr uint8_t LCD_SDA_PIN            = 21;
    constexpr uint8_t LCD_SCL_PIN            = 22;
    constexpr uint8_t LCD_I2C_ADDR           = 0x27;

    // ── MP3 Module (DFPlayer Mini via HardwareSerial) ────────────────────────
    constexpr int MP3_RX_PIN                 = 33; // ESP32 RX <- DFPlayer TX
    constexpr int MP3_TX_PIN                 = 32; // ESP32 TX -> DFPlayer RX
}
