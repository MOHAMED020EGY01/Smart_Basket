#pragma once

#include <Arduino.h>

namespace TestHandler
{
    // Checks if the incoming line is a diagnostic command and handles it immediately.
    // Returns true if handled, false otherwise.
    bool handleCommand(const char* line);

    // Periodically updates active test state (e.g. limit switch stopping and safety timeouts)
    void update();
}
