#pragma once

#include <Arduino.h>

// =============================================================================
// firmware_cam/src/WIFI/wifi.h
//
// WiFi management: NVS credential loading, STA connect, on-demand SoftAP
// provisioning portal, auto-reconnect, and status queries.
//
// Core assignment:
//   - init() / connectSTA() / startPortal() / stopPortal() run on Core 0.
//   - isConnected() / getServerUrl() are safe to call from any core (read-only).
// =============================================================================

namespace WiFiModule
{
    // ── Initialisation ────────────────────────────────────────────────────────

    /// Load NVS credentials (falling back to secrets.h), then attempt STA.
    /// Returns true if STA connected within timeout.
    bool init();

    // ── Status ────────────────────────────────────────────────────────────────

    /// Returns true if STA is currently associated.
    bool isConnected();

    /// Returns true if the provisioning AP portal is currently active.
    bool isPortalActive();

    /// Returns the number of stations currently associated with the SoftAP.
    int getApClients();

    /// Returns the active server URL (NVS-persisted or secrets.h fallback).
    const char* getServerUrl();

    /// Returns the last STA / portal error message (empty string if none).
    const char* getLastError();

    /// Returns the dynamically generated Basket ID: "SC-<LAST6HEX>" based on device MAC.
    const char* getBasketId();

    /// Returns the formatted MAC address string: "XX:XX:XX:XX:XX:XX".
    const char* getMacAddress();

    // ── Reconnect (non-blocking, call every loop) ─────────────────────────────

    /// Attempt non-blocking STA reconnect when disconnected.
    void checkReconnect();

    // ── On-demand SoftAP Provisioning Portal ─────────────────────────────────

    /// Start the SoftAP + HTTP provisioning server on Core 0.
    /// Blocks until credentials are saved OR AP_PORTAL_TIMEOUT_MS elapses.
    /// Call only when WiFi STA fails; stops AP automatically when done.
    void startPortal();

    /// Force-stop AP and HTTP server immediately.
    void stopPortal();

    /// Must be called in the Core 0 task loop while portal is active.
    void handlePortalClients();
}
