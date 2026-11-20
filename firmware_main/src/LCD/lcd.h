#pragma once

#include <Arduino.h>

// =============================================================================
// firmware_main/src/LCD/lcd.h
//
// 16x2 I2C LCD driver. Updates display only on change to avoid flicker.
// =============================================================================

namespace LCD
{
    bool init();

    // Clears and writes line 0 and line 1.
    // If text matches current display buffer, no I2C transaction occurs.
    void show(const char* line0, const char* line1 = "");

    void showReady();
    void showScan();
    void showProcess();
    void showAccepted(const char* className);
    void showReject();
    void showError(const char* errorCode);
    void showThanks();
    void setBacklight(bool enable);
}
