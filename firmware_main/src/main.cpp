// firmware_main/src/main.cpp
// ESP32-WROOM-32U Main Entry Point — Air-Gapped Real-time Controller

#include <Arduino.h>
#include "WORKFLOW/workflow.h"

void setup()
{
    Workflow::init();
}

void loop()
{
    Workflow::update();
}
