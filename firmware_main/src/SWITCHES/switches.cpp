#include "switches.h"
#include "../CONFIG/pins.h"
#include "../CONFIG/timing_config.h"

namespace Switches
{
    // Switch is wired between GPIO and GND with internal pull-up:
    // Pressed = LOW, Released = HIGH
    constexpr int ACTIVE_LEVEL = LOW;

    constexpr size_t NUM_SWITCHES = static_cast<size_t>(SwitchId::COUNT);

    static bool debouncedState[NUM_SWITCHES] = { false };
    static int lastSampleLevel[NUM_SWITCHES] = { HIGH };
    static unsigned long lastChangeTime[NUM_SWITCHES] = { 0 };

    void init()
    {
        for (size_t i = 0; i < NUM_SWITCHES; ++i)
        {
            const uint8_t pin = SwitchMap::getPin(static_cast<SwitchId>(i));
            if (pin != 0xFF)
            {
                pinMode(pin, INPUT_PULLUP);
            }
            debouncedState[i] = false;
            lastSampleLevel[i] = HIGH;
            lastChangeTime[i] = 0;
        }
    }

    void update()
    {
        const unsigned long now = millis();

        for (size_t i = 0; i < NUM_SWITCHES; ++i)
        {
            const uint8_t pin = SwitchMap::getPin(static_cast<SwitchId>(i));
            if (pin == 0xFF)
            {
                continue;
            }

            const int currentLevel = digitalRead(pin);

            if (currentLevel != lastSampleLevel[i])
            {
                lastChangeTime[i] = now;
                lastSampleLevel[i] = currentLevel;
            }

            if ((now - lastChangeTime[i]) >= TimingConfig::SWITCH_DEBOUNCE_MS)
            {
                debouncedState[i] = (currentLevel == ACTIVE_LEVEL);
            }
        }
    }

    bool isPressed(SwitchId id)
    {
        const size_t idx = static_cast<size_t>(id);
        if (idx >= NUM_SWITCHES)
        {
            return false;
        }

        return debouncedState[idx];
    }

    bool hasSwitchFault(SwitchId openId, SwitchId closeId)
    {
        return isPressed(openId) && isPressed(closeId);
    }

    uint8_t getRawState()
    {
        uint8_t packed = 0;
        for (size_t i = 0; i < NUM_SWITCHES; ++i)
        {
            if (debouncedState[i])
            {
                packed |= (1 << i);
            }
        }
        return packed;
    }
}
