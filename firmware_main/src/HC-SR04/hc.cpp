#include "hc.h"
#include "hc_config.h"
#include "../CONFIG/pins.h"

namespace HCModule
{
    static volatile bool isEnabled = false;
    static volatile unsigned long echoRiseTimeUs = 0;
    static volatile unsigned long echoDurationUs = 0;
    static volatile bool newReadingAvailable = false;
    static volatile bool waitingForEcho = false;
    static portMUX_TYPE mux = portMUX_INITIALIZER_UNLOCKED;

    static unsigned long lastTriggerTimeMs = 0;
    static unsigned long stableStartTime = 0;
    static float latestDistanceCm = -1.0f;

    // ISR for ECHO pin state changes
    static void IRAM_ATTR echoISR()
    {
        const uint32_t nowUs = micros();
        const int pinState = digitalRead(Pins::HC_ECHO_PIN);

        if (pinState == HIGH)
        {
            echoRiseTimeUs = nowUs;
            waitingForEcho = true;
        }
        else
        {
            if (waitingForEcho && echoRiseTimeUs > 0)
            {
                const uint32_t duration = nowUs - echoRiseTimeUs;
                // Noise filter: Echo must be between 150us (~2.5cm) and 25000us (~430cm)
                if (duration >= 150 && duration <= 25000)
                {
                    portENTER_CRITICAL_ISR(&mux);
                    echoDurationUs = duration;
                    newReadingAvailable = true;
                    portEXIT_CRITICAL_ISR(&mux);
                }
                waitingForEcho = false;
            }
        }
    }

    bool init()
    {
        pinMode(Pins::HC_TRIG_PIN, OUTPUT);
        pinMode(Pins::HC_ECHO_PIN, INPUT);
        digitalWrite(Pins::HC_TRIG_PIN, LOW);

        isEnabled = false;
        stableStartTime = 0;
        lastTriggerTimeMs = 0;
        latestDistanceCm = -1.0f;
        waitingForEcho = false;
        newReadingAvailable = false;

        // Attach non-blocking interrupt on ECHO pin
        attachInterrupt(digitalPinToInterrupt(Pins::HC_ECHO_PIN), echoISR, CHANGE);
        return true;
    }

    void enable()
    {
        isEnabled = true;
        stableStartTime = 0;
        lastTriggerTimeMs = millis();
    }

    void disable()
    {
        isEnabled = false;
        stableStartTime = 0;
        waitingForEcho = false;
    }

    // Trigger a non-blocking 10us ultrasonic pulse
    void sendTrigger()
    {
        digitalWrite(Pins::HC_TRIG_PIN, LOW);
        delayMicroseconds(2);
        digitalWrite(Pins::HC_TRIG_PIN, HIGH);
        delayMicroseconds(10);
        digitalWrite(Pins::HC_TRIG_PIN, LOW);
        lastTriggerTimeMs = millis();
    }

    float updateDistance()
    {
        const unsigned long now = millis();

        // 1. Process newly received echo duration if available
        if (newReadingAvailable)
        {
            uint32_t dur = 0;
            portENTER_CRITICAL(&mux);
            dur = echoDurationUs;
            newReadingAvailable = false;
            portEXIT_CRITICAL(&mux);

            if (dur > 0)
            {
                latestDistanceCm = (static_cast<float>(dur) * 0.0343f) / 2.0f;
            }
        }

        // 2. Watchdog timeout: if waiting for echo exceeds 35ms, reset
        if (waitingForEcho && (now - lastTriggerTimeMs > 35))
        {
            waitingForEcho = false;
            latestDistanceCm = -1.0f; // Out of range or absorbed
        }

        // 3. Trigger pulse at safe intervals (every 50ms)
        if (now - lastTriggerTimeMs >= HCConfig::POLL_INTERVAL_MS && !waitingForEcho)
        {
            sendTrigger();
        }

        return latestDistanceCm;
    }

    float readDistanceCm()
    {
        // If a reading is fresh, return it; otherwise trigger and wait briefly
        updateDistance();
        
        // If no valid reading yet or older than interval, do one quick synchronous sample for test diagnostics
        if (latestDistanceCm <= 0.0f)
        {
            sendTrigger();
            const unsigned long startWait = millis();
            while (millis() - startWait < 30)
            {
                if (newReadingAvailable)
                {
                    updateDistance();
                    break;
                }
                delay(1);
            }
        }
        return latestDistanceCm;
    }

    bool wasTriggered()
    {
        if (!isEnabled) return false;

        const float distance = updateDistance();
        const unsigned long now = millis();

        if (distance > 0.0f && distance <= HCConfig::DETECT_DISTANCE_CM)
        {
            if (stableStartTime == 0)
            {
                stableStartTime = now;
            }
            else if (now - stableStartTime >= HCConfig::STABILITY_MS)
            {
                stableStartTime = 0;
                return true;
            }
        }
        else
        {
            stableStartTime = 0;
        }

        return false;
    }
}
