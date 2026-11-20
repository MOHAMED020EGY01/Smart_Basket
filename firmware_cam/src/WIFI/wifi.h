#pragma once

#include <Arduino.h>

// =============================================================================
// firmware_cam/src/WIFI/wifi.h
//
// WiFi management: connects to station mode, auto-reconnect, status query.
// =============================================================================

namespace WiFiModule
{
    // Initializes and connects to WiFi using credentials from secrets.h
    // Returns true if connected within timeout.
    bool init();

    // Returns true if WiFi is currently connected.
    bool isConnected();

    // Reconnect attempt if disconnected (non-blocking trigger)
    void checkReconnect();
}
