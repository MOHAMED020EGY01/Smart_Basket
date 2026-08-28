#pragma once

namespace HCModule
{
    bool init();

    void enable();

    void disable();

    bool isObjectDetected();

    float getDistanceCm();

    bool wasTriggered();
}