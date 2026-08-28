#include "servo.h"
#include "servo_config.h"

#include <Arduino.h>


namespace ServoModule
{

static bool servo1Moving = false;
static bool servo2Moving = false;


// =====================================================
// Convert Microseconds → LEDC Duty
// =====================================================

static uint32_t pulseToDuty(uint32_t pulseUs)
{
    constexpr uint32_t PERIOD_US =
        1000000UL / ServoConfig::PWM_FREQUENCY;

    constexpr uint32_t MAX_DUTY =
        (1UL << ServoConfig::PWM_RESOLUTION) - 1;

    return (
        pulseUs * MAX_DUTY
    ) / PERIOD_US;
}


// =====================================================
// Get Pin
// =====================================================

static int getPin(int servoId)
{
    switch (servoId)
    {
        case 1:
            return ServoConfig::SERVO_1_PIN;

        case 2:
            return ServoConfig::SERVO_2_PIN;

        default:
            return -1;
    }
}


// =====================================================
// Set Moving State
// =====================================================

static void setMoving(
    int servoId,
    bool moving
)
{
    if (servoId == 1)
        servo1Moving = moving;

    else if (servoId == 2)
        servo2Moving = moving;
}


// =====================================================
// Write Pulse
// =====================================================

static bool writePulse(
    int servoId,
    uint32_t pulseUs
)
{
    const int pin = getPin(servoId);

    if (pin < 0)
        return false;

    const uint32_t duty =
        pulseToDuty(pulseUs);

    ledcWrite(
        pin,
        duty
    );

    return true;
}


// =====================================================
// Initialize
// =====================================================

bool init()
{
    const bool servo1Attached =
        ledcAttach(
            ServoConfig::SERVO_1_PIN,
            ServoConfig::PWM_FREQUENCY,
            ServoConfig::PWM_RESOLUTION
        );

    const bool servo2Attached =
        ledcAttach(
            ServoConfig::SERVO_2_PIN,
            ServoConfig::PWM_FREQUENCY,
            ServoConfig::PWM_RESOLUTION
        );


    if (!servo1Attached || !servo2Attached)
    {
        Serial.println(
            "[Servo] PWM attach failed"
        );

        return false;
    }


    // Stop both servos
    writePulse(
        1,
        ServoConfig::STOP_PULSE_US
    );

    writePulse(
        2,
        ServoConfig::STOP_PULSE_US
    );


    servo1Moving = false;
    servo2Moving = false;


    Serial.println("[Servo] Initialized");
    Serial.println("[Servo] Mode: Continuous Rotation");

    Serial.print("[Servo] STOP: ");
    Serial.print(ServoConfig::STOP_PULSE_US);
    Serial.println(" us");

    Serial.print("[Servo] FORWARD: ");
    Serial.print(ServoConfig::FORWARD_PULSE_US);
    Serial.println(" us");

    Serial.print("[Servo] REVERSE: ");
    Serial.print(ServoConfig::REVERSE_PULSE_US);
    Serial.println(" us");


    return true;
}


// =====================================================
// Forward
// =====================================================

bool forward(int servoId)
{
    if (
        !writePulse(
            servoId,
            ServoConfig::FORWARD_PULSE_US
        )
    )
    {
        return false;
    }

    setMoving(
        servoId,
        true
    );

    Serial.print("[Servo] Servo ");
    Serial.print(servoId);
    Serial.println(" -> FORWARD");

    return true;
}


// =====================================================
// Reverse
// =====================================================

bool reverse(int servoId)
{
    if (
        !writePulse(
            servoId,
            ServoConfig::REVERSE_PULSE_US
        )
    )
    {
        return false;
    }

    setMoving(
        servoId,
        true
    );

    Serial.print("[Servo] Servo ");
    Serial.print(servoId);
    Serial.println(" -> REVERSE");

    return true;
}


// =====================================================
// Stop
// =====================================================

bool stop(int servoId)
{
    if (
        !writePulse(
            servoId,
            ServoConfig::STOP_PULSE_US
        )
    )
    {
        return false;
    }

    setMoving(
        servoId,
        false
    );

    Serial.print("[Servo] Servo ");
    Serial.print(servoId);
    Serial.println(" -> STOP");

    return true;
}


// =====================================================
// Moving State
// =====================================================

bool isMoving(int servoId)
{
    switch (servoId)
    {
        case 1:
            return servo1Moving;

        case 2:
            return servo2Moving;

        default:
            return false;
    }
}

}