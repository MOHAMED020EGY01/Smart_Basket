#include "hc.h"
#include "hc_config.h"
#include "../CONFIG/system_config.h"

namespace HCModule
{
    static bool isEnabled = true;
    static unsigned long detectionStartTime = 0;
    static bool objectInSight = false;
    static bool triggerFired = false;

    bool init()
    {
        pinMode(HCConfig::TRIG_PIN, OUTPUT);
        pinMode(HCConfig::ECHO_PIN, INPUT);

        digitalWrite(HCConfig::TRIG_PIN, LOW);

        isEnabled = true;
        detectionStartTime = 0;
        objectInSight = false;
        triggerFired = false;

        return true;
    }

    void enable()
    {
        isEnabled = true;
        detectionStartTime = 0;
        objectInSight = false;
        triggerFired = false;
    }

    void disable()
    {
        isEnabled = false;
        detectionStartTime = 0;
        objectInSight = false;
        triggerFired = false;
    }

    float readDistanceCm()
    {
        digitalWrite(HCConfig::TRIG_PIN, LOW);
        delayMicroseconds(2);
        digitalWrite(HCConfig::TRIG_PIN, HIGH);
        delayMicroseconds(10);
        digitalWrite(HCConfig::TRIG_PIN, LOW);

        const unsigned long duration = pulseIn(HCConfig::ECHO_PIN, HIGH, SystemConfig::HC_ECHO_TIMEOUT_US);

        if (duration == 0)
        {
            return -1.0f;
        }

        // Speed of sound = 343 m/s = 0.0343 cm/us -> round trip / 2
        return (duration * 0.0343f) / 2.0f;
    }

    bool wasTriggered()
    {
        if (!isEnabled)
        {
            return false;
        }

        const float distance = readDistanceCm();
        const unsigned long now = millis();

        const bool presentNow = (distance > 0.0f && distance <= SystemConfig::HC_DETECT_DISTANCE_CM);

        if (presentNow)
        {
            if (!objectInSight)
            {
                // First instant object entered detection zone
                objectInSight = true;
                detectionStartTime = now;
                triggerFired = false;
            }
            else if (!triggerFired)
            {
                // Has object been continuously present for the stability duration?
                if (now - detectionStartTime >= SystemConfig::HC_STABILITY_MS)
                {
                    triggerFired = true;
                    return true;
                }
            }
        }
        else
        {
            // Object left before reaching stability or after trigger fired
            objectInSight = false;
            detectionStartTime = 0;
            triggerFired = false;
        }

        return false;
    }
}
