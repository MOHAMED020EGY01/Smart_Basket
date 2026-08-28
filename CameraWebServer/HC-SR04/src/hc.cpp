#include "hc.h"
#include "hc_config.h"

#include <Arduino.h>


namespace HCModule
{

// =====================================================
// Internal State
// =====================================================

static float currentDistanceCm = -1.0f;

static bool objectDetected = false;

static bool previousButtonState = HIGH;

static unsigned long lastButtonChangeMs = 0;

static bool isEnabled = true;


// =====================================================
// Enable / Disable Controls
// =====================================================

void enable()
{
    isEnabled = true;
}

void disable()
{
    isEnabled = false;
    objectDetected = false;
}


// =====================================================
// HC-SR04 Measurement
// =====================================================

static float measureDistanceCm()
{
    digitalWrite(
        HCConfig::TRIG_PIN,
        LOW
    );

    delayMicroseconds(2);


    digitalWrite(
        HCConfig::TRIG_PIN,
        HIGH
    );

    delayMicroseconds(10);


    digitalWrite(
        HCConfig::TRIG_PIN,
        LOW
    );


    unsigned long duration =
        pulseIn(
            HCConfig::ECHO_PIN,
            HIGH,
            HCConfig::ECHO_TIMEOUT_US
        );


    if (duration == 0)
    {
        return -1.0f;
    }


    return (
        duration * 0.0343f
    ) / 2.0f;
}


// =====================================================
// Initialize
// =====================================================

bool init()
{
    Serial.println(
        "[HC] Initializing..."
    );


    if (HCConfig::DEVELOPMENT_MODE)
    {
        pinMode(
            HCConfig::BUTTON_PIN,
            INPUT_PULLUP
        );

        previousButtonState = HIGH;

        lastButtonChangeMs =
            millis();


        Serial.println(
            "[HC] Mode: DEVELOPMENT BUTTON"
        );

        Serial.print(
            "[HC] Button GPIO: "
        );

        Serial.println(
            HCConfig::BUTTON_PIN
        );
    }
    else
    {
        pinMode(
            HCConfig::TRIG_PIN,
            OUTPUT
        );

        pinMode(
            HCConfig::ECHO_PIN,
            INPUT
        );


        digitalWrite(
            HCConfig::TRIG_PIN,
            LOW
        );


        Serial.println(
            "[HC] Mode: HC-SR04"
        );


        Serial.print(
            "[HC] TRIG GPIO: "
        );

        Serial.println(
            HCConfig::TRIG_PIN
        );


        Serial.print(
            "[HC] ECHO GPIO: "
        );

        Serial.println(
            HCConfig::ECHO_PIN
        );


        Serial.print(
            "[HC] Detection distance: "
        );

        Serial.print(
            HCConfig::DETECTION_DISTANCE_CM
        );

        Serial.println(
            " cm"
        );
    }


    return true;
}


// =====================================================
// Development Button
// =====================================================

static bool readButton()
{
    const bool currentState =
        digitalRead(
            HCConfig::BUTTON_PIN
        );


    const unsigned long now =
        millis();


    if (
        currentState !=
        previousButtonState
    )
    {
        lastButtonChangeMs =
            now;

        previousButtonState =
            currentState;
    }


    if (
        now - lastButtonChangeMs
        < HCConfig::BUTTON_DEBOUNCE_MS
    )
    {
        return false;
    }


    // Active LOW
    return (
        currentState == LOW
    );
}


// =====================================================
// Object Detection
// =====================================================

bool isObjectDetected()
{
    if (HCConfig::DEVELOPMENT_MODE)
    {
        objectDetected =
            readButton();

        return objectDetected;
    }


    currentDistanceCm =
        measureDistanceCm();


    if (
        currentDistanceCm > 0.0f
        &&
        currentDistanceCm
        <= HCConfig::DETECTION_DISTANCE_CM
    )
    {
        objectDetected = true;
    }
    else
    {
        objectDetected = false;
    }


    return objectDetected;
}


// =====================================================
// Distance
// =====================================================

float getDistanceCm()
{
    if (HCConfig::DEVELOPMENT_MODE)
    {
        return -1.0f;
    }


    currentDistanceCm =
        measureDistanceCm();


    return currentDistanceCm;
}


// =====================================================
// Trigger
// =====================================================

bool wasTriggered()
{
    static bool previousDetected =
        false;

    if (!isEnabled)
    {
        previousDetected = false;
        return false;
    }

    const bool detected =
        isObjectDetected();


    const bool triggered =
        detected &&
        !previousDetected;


    previousDetected =
        detected;


    return triggered;
}

}