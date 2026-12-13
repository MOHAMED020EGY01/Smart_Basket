#pragma once

// =============================================================================
// firmware_main/src/CONFIG/secrets.example.h
//
// NOTE: ESP32-WROOM is physically air-gapped and network-isolated by design.
// It has NO Wi-Fi or Bluetooth radios enabled and communicates strictly via
// hardware UART with ESP32-CAM.
// No Wi-Fi or server credentials are used or stored on this microcontroller.
// =============================================================================

namespace Secrets
{
    // Reserved for local hardware test tokens if ever needed in future diagnostics
    constexpr const char* TEST_API_TOKEN = "smartcart-test-token-change-me";
}
