#pragma once

#include <Arduino.h>

namespace HCModule
{
    bool init();
    void enable();
    void disable();
    bool wasTriggered();
    float readDistanceCm();
}
